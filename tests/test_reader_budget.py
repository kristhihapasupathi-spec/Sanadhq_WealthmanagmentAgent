"""The reader must stop at the cap, not crash through it.

Running out of budget mid-document is normal, not exceptional: a 258-page
annual report will exhaust any sane cap. So the reader stops cleanly, keeps
every fact it already verified, and says it stopped because of the budget --
rather than raising and throwing away the work the quota already paid for.
"""

import json

import pytest

from sanad.agents.budget import Budget
from sanad.agents.filings import FilingsReader
from sanad.agents.llm import FakeModel

DOC = "test-filing.pdf"


def _pages(n):
    """n pages, each carrying a quotable sentence the reader can verify."""
    return {i: f"Total debt was {i}00 million as at 31 December 2025." for i in range(1, n + 1)}


def _reply(page):
    return json.dumps(
        [
            {
                "key": "total_debt",
                "value": f"{page}00",
                "unit": "AED_MN",
                "period": "FY2025",
                "quote": f"Total debt was {page}00 million",
            }
        ]
    )


def test_the_reader_stops_when_the_budget_runs_out(tmp_path):
    budget = Budget(limit=2, path=tmp_path / "ledger.jsonl")
    model = FakeModel([_reply(1), _reply(2), _reply(3), _reply(4), _reply(5)])

    out = FilingsReader(model, budget=budget).read_pages(_pages(5), doc=DOC)

    assert out.model_calls == 2
    assert out.stopped_on_budget is True


def test_it_keeps_the_facts_the_quota_already_paid_for(tmp_path):
    budget = Budget(limit=2, path=tmp_path / "ledger.jsonl")
    model = FakeModel([_reply(1), _reply(2), _reply(3)])

    out = FilingsReader(model, budget=budget).read_pages(_pages(5), doc=DOC)

    assert len(out.facts) == 2
    assert [f.page for f in out.facts] == [1, 2]


def test_every_call_made_is_charged_to_the_ledger(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    budget = Budget(limit=3, path=ledger)
    model = FakeModel([_reply(1), _reply(2), _reply(3)])

    FilingsReader(model, budget=budget).read_pages(_pages(3), doc=DOC)

    assert Budget(limit=3, path=ledger).spent() == 3


def test_the_charge_records_which_document_and_page_it_paid_for(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    budget = Budget(limit=2, path=ledger)

    FilingsReader(FakeModel([_reply(1), _reply(2)])).read_pages  # not called
    FilingsReader(FakeModel([_reply(1), _reply(2)]), budget=budget).read_pages(
        _pages(2), doc=DOC
    )

    notes = [c.note for c in Budget(limit=2, path=ledger).ledger()]
    assert all(DOC in n for n in notes)
    assert any("page 1" in n for n in notes)


def test_a_self_correction_retry_is_charged_too(tmp_path):
    """A retry is a real call on the subscription, so it must cost budget."""
    ledger = tmp_path / "ledger.jsonl"
    budget = Budget(limit=5, path=ledger)
    # First reply offers an entry whose quote is not on the page: all refused,
    # which triggers the one self-correction. The retry then succeeds.
    bad = json.dumps([{"key": "total_debt", "value": "100", "unit": "AED_MN",
                       "period": "FY2025", "quote": "a sentence that is not there"}])
    model = FakeModel([bad, _reply(1)])

    out = FilingsReader(model, budget=budget).read_pages({1: _pages(1)[1]}, doc=DOC)

    assert out.retries == 1
    assert out.model_calls == 2
    assert Budget(limit=5, path=ledger).spent() == 2


def test_a_reader_with_no_budget_is_unconstrained(tmp_path):
    """The budget is opt-in; tests and fixtures must not need one."""
    model = FakeModel([_reply(i) for i in range(1, 4)])
    out = FilingsReader(model).read_pages(_pages(3), doc=DOC)
    assert out.model_calls == 3
    assert out.stopped_on_budget is False


def test_an_exhausted_budget_reads_nothing_and_says_so(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    Budget(limit=2, path=ledger).charge(2, note="spent elsewhere")
    budget = Budget(limit=2, path=ledger)

    out = FilingsReader(FakeModel([_reply(1)]), budget=budget).read_pages(
        _pages(3), doc=DOC
    )

    assert out.model_calls == 0
    assert out.facts == []
    assert out.stopped_on_budget is True


def test_blank_pages_cost_nothing(tmp_path):
    """A page with no text never reaches the model, so it must not be charged."""
    ledger = tmp_path / "ledger.jsonl"
    budget = Budget(limit=10, path=ledger)
    pages = {1: _pages(1)[1], 2: "   ", 3: _pages(3)[3]}

    out = FilingsReader(FakeModel([_reply(1), _reply(3)]), budget=budget).read_pages(
        pages, doc=DOC
    )

    assert out.model_calls == 2
    assert Budget(limit=10, path=ledger).spent() == 2
