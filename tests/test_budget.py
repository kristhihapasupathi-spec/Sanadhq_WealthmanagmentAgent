"""The page budget: a cap the system cannot talk itself past.

The engine is a human's Claude subscription, so every page read costs them
quota. A budget that resets each run is not a budget -- the fifth run spends
the same hundred pages again. So the ledger lives on disk and the cap is
cumulative.
"""

from pathlib import Path

import pytest

from sanad.agents.budget import Budget, BudgetExceeded


def test_a_fresh_budget_has_its_whole_limit_available(tmp_path):
    b = Budget(limit=100, path=tmp_path / "ledger.jsonl")
    assert b.spent() == 0
    assert b.remaining() == 100


def test_charging_reduces_what_is_left(tmp_path):
    b = Budget(limit=10, path=tmp_path / "ledger.jsonl")
    b.charge(3, note="aldar presentation p13")
    assert b.spent() == 3
    assert b.remaining() == 7


def test_the_cap_is_cumulative_across_runs(tmp_path):
    """The point of the whole module. A new process must see the old spend."""
    ledger = tmp_path / "ledger.jsonl"
    Budget(limit=100, path=ledger).charge(40, note="run one")
    Budget(limit=100, path=ledger).charge(35, note="run two")

    third_run = Budget(limit=100, path=ledger)
    assert third_run.spent() == 75
    assert third_run.remaining() == 25


def test_it_refuses_to_spend_past_the_cap(tmp_path):
    b = Budget(limit=5, path=tmp_path / "ledger.jsonl")
    b.charge(5, note="all of it")
    with pytest.raises(BudgetExceeded):
        b.check(1)


def test_the_refusal_says_what_was_spent_and_what_was_asked(tmp_path):
    b = Budget(limit=5, path=tmp_path / "ledger.jsonl")
    b.charge(5, note="all of it")
    with pytest.raises(BudgetExceeded) as exc:
        b.check(3)
    message = str(exc.value)
    assert "5" in message and "3" in message
    assert "budget" in message.lower()


def test_an_over_cap_charge_records_nothing(tmp_path):
    """A rejected charge must not half-land, or the ledger lies."""
    ledger = tmp_path / "ledger.jsonl"
    b = Budget(limit=5, path=ledger)
    b.charge(4, note="fine")
    with pytest.raises(BudgetExceeded):
        b.charge(4, note="too much")
    assert Budget(limit=5, path=ledger).spent() == 4


def test_a_zero_limit_permits_nothing(tmp_path):
    b = Budget(limit=0, path=tmp_path / "ledger.jsonl")
    assert b.remaining() == 0
    with pytest.raises(BudgetExceeded):
        b.check(1)


def test_affordable_trims_a_request_to_what_is_left(tmp_path):
    b = Budget(limit=10, path=tmp_path / "ledger.jsonl")
    b.charge(7, note="spent")
    assert b.affordable(50) == 3
    assert b.affordable(2) == 2


def test_affordable_is_zero_not_negative_when_exhausted(tmp_path):
    b = Budget(limit=4, path=tmp_path / "ledger.jsonl")
    b.charge(4, note="spent")
    assert b.affordable(10) == 0


def test_the_ledger_records_what_each_charge_was_for(tmp_path):
    """So a human can audit where their quota went."""
    ledger = tmp_path / "ledger.jsonl"
    b = Budget(limit=10, path=ledger)
    b.charge(2, note="aldar p13")
    b.charge(1, note="dib p40")

    entries = Budget(limit=10, path=ledger).ledger()
    assert [e.pages for e in entries] == [2, 1]
    assert [e.note for e in entries] == ["aldar p13", "dib p40"]
    assert all(e.at for e in entries)


def test_a_corrupt_ledger_line_is_not_silently_treated_as_zero_spend(tmp_path):
    """Failing open on a damaged ledger would spend the user's quota twice."""
    ledger = tmp_path / "ledger.jsonl"
    Budget(limit=10, path=ledger).charge(3, note="real")
    with open(ledger, "a", encoding="utf-8") as fh:
        fh.write("{not json at all\n")

    with pytest.raises(ValueError, match="ledger"):
        Budget(limit=10, path=ledger).spent()


def test_a_missing_ledger_file_is_a_fresh_budget_not_an_error(tmp_path):
    b = Budget(limit=10, path=tmp_path / "does" / "not" / "exist.jsonl")
    assert b.spent() == 0


def test_a_negative_limit_is_rejected_at_construction(tmp_path):
    with pytest.raises(ValueError):
        Budget(limit=-1, path=tmp_path / "ledger.jsonl")


def test_charging_zero_or_fewer_pages_is_rejected(tmp_path):
    b = Budget(limit=10, path=tmp_path / "ledger.jsonl")
    with pytest.raises(ValueError):
        b.charge(0, note="nothing")
