"""Deciding whether to keep reading.

An agent that always reads one more page is not diligent, it is expensive. An
agent that stops as soon as it has something is not efficient, it is careless.
The decision needs a rule, and the rule needs to name what it weighed.

Three things end a run: the question is answered, the quota is gone, or
reading more has stopped producing anything. Everything else continues.
"""

import pytest

from sanad.agents.budget import Budget
from sanad.agents.coordinator import Decision, stop_or_continue


def _budget(tmp_path, limit, spent=0):
    b = Budget(limit=limit, path=tmp_path / "ledger.jsonl")
    if spent:
        b.charge(spent, note="already spent")
    return b


def test_it_stops_when_the_evidence_answers_the_question(tmp_path):
    d = stop_or_continue(
        budget=_budget(tmp_path, 100), missing=[], facts_last_pass=12, pages_left=40
    )
    assert d.stop is True
    assert "answers the question" in d.reason.lower()


def test_it_stops_when_the_quota_is_gone(tmp_path):
    d = stop_or_continue(
        budget=_budget(tmp_path, 10, spent=10),
        missing=["ebitda"],
        facts_last_pass=5,
        pages_left=40,
    )
    assert d.stop is True
    assert "budget" in d.reason.lower()


def test_running_out_of_quota_with_gaps_left_is_reported_as_incomplete(tmp_path):
    """Stopping because the money ran out is not the same as being finished."""
    d = stop_or_continue(
        budget=_budget(tmp_path, 10, spent=10),
        missing=["ebitda", "lease_liability"],
        facts_last_pass=5,
        pages_left=40,
    )
    assert d.stop is True
    assert d.complete is False
    assert "ebitda" in d.reason


def test_it_stops_when_more_reading_stopped_producing_anything(tmp_path):
    """Diminishing returns: pages that yield nothing will keep yielding nothing."""
    d = stop_or_continue(
        budget=_budget(tmp_path, 100), missing=["ebitda"], facts_last_pass=0,
        pages_left=40,
    )
    assert d.stop is True
    assert "nothing" in d.reason.lower() or "no new" in d.reason.lower()


def test_it_continues_while_there_are_gaps_quota_and_pages(tmp_path):
    d = stop_or_continue(
        budget=_budget(tmp_path, 100, spent=20), missing=["ebitda"],
        facts_last_pass=7, pages_left=40,
    )
    assert d.stop is False
    assert d.complete is False


def test_it_stops_when_there_are_no_pages_left_to_read(tmp_path):
    d = stop_or_continue(
        budget=_budget(tmp_path, 100), missing=["ebitda"], facts_last_pass=5,
        pages_left=0,
    )
    assert d.stop is True
    assert "page" in d.reason.lower()


def test_a_completed_run_is_marked_complete(tmp_path):
    d = stop_or_continue(
        budget=_budget(tmp_path, 100), missing=[], facts_last_pass=3, pages_left=10
    )
    assert d.complete is True


def test_the_decision_states_what_it_weighed(tmp_path):
    """A decision a human cannot audit is not a decision, it is a mood."""
    d = stop_or_continue(
        budget=_budget(tmp_path, 100, spent=20), missing=["ebitda"],
        facts_last_pass=7, pages_left=40,
    )
    assert d.budget_left == 80
    assert d.missing == ["ebitda"]
    assert d.reason


def test_the_answered_question_wins_over_remaining_quota(tmp_path):
    """Having money left is not a reason to keep spending it."""
    d = stop_or_continue(
        budget=_budget(tmp_path, 100), missing=[], facts_last_pass=9, pages_left=99
    )
    assert d.stop is True
    assert d.complete is True


def test_negative_pages_left_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        stop_or_continue(
            budget=_budget(tmp_path, 10), missing=[], facts_last_pass=1, pages_left=-1
        )
