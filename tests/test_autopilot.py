"""The autopilot: one goal in, the five agent steps, and the limits it keeps.

These pin the promises the judges' screen makes: every step is taken by the
agent that owns the skill, nothing is spent or sent without a person, an
untested limit is never reported as kept, and changing an input changes the
outcome -- so the screen cannot be a recording.
"""

from pathlib import Path

import pytest

import sanad.skills.catalogue  # noqa: F401  (registers the skills)
from sanad import autopilot as ap
from sanad.agents.budget import DEFAULT_LEDGER
from sanad.agents.store import SqliteEvidenceStore
from sanad.skills.registry import all_skills

DB = Path("data/evidence/sanad.db")
OWNERS = {s.id: s.agent for s in all_skills()}
PEOPLE = {"Chief Risk & Compliance Officer", "Chief Investment Officer"}


@pytest.fixture(scope="module")
def store():
    if not DB.exists():
        pytest.skip("no evidence store")
    return SqliteEvidenceStore(str(DB))


def _ledger():
    return Path(DEFAULT_LEDGER).read_text(encoding="utf-8") if Path(DEFAULT_LEDGER).exists() else ""


def test_an_answerable_question_is_answered_cited_gated_and_left_for_a_person(store):
    run = ap.company_question(store, "aldar", record=False)
    assert run.outcome == "answered"
    assert [s.agent for s in run.steps][-1] == "Chief Risk & Compliance Officer"
    assert any(s.tool == "cite-page" and "p.13" in " ".join(s.detail) for s in run.steps)
    assert run.approval and "Approve" in run.approval["options"]


def test_an_unanswerable_question_is_refused_and_nothing_is_spent(store):
    before = _ledger()
    run = ap.company_question(store, "dib", "bank-capital-headroom", record=False)
    assert run.outcome == "refused"
    assert "Nothing was guessed" in run.result
    assert _ledger() == before, "planning a reading must not charge the page budget"


def test_an_unknown_company_is_refused_not_guessed(store):
    run = ap.company_question(store, "emaar", record=False)
    assert run.outcome == "refused" and len(run.steps) == 1


def test_every_step_is_taken_by_the_agent_that_owns_its_skill(store):
    runs = [ap.company_question(store, "aldar", record=False),
            ap.company_question(store, "dib", "bank-capital-headroom", record=False),
            ap.client_review(record=False), ap.token_check(record=False)]
    for run in runs:
        for s in run.steps:
            if s.tool in OWNERS and s.agent not in PEOPLE:
                assert OWNERS[s.tool] == s.agent, (s.tool, s.agent, OWNERS[s.tool])


def test_the_client_review_never_reports_an_untested_limit_as_kept():
    run = ap.client_review(record=False)
    rules = next(s for s in run.steps if s.tool == "ips-monitor")
    assert "3 unknown" in rules.result
    assert run.outcome == "breaches"


def test_changing_the_client_changes_the_outcome():
    """Sell enough Developer A shares and the concentration breach goes away."""
    base = ap.client_review(record=False)
    sold = ap.client_review(ap.client_file(holdings={"Developer A shares": 100_000}), record=False)
    assert "R4 Concentration" in " ".join(next(s for s in base.steps if s.tool == "ips-monitor").detail
                                          ).split("R5")[0] and "red" in base.steps[2].detail[3]
    assert "green" in next(s for s in sold.steps if s.tool == "ips-monitor").detail[3]


def test_changing_the_token_changes_the_outcome():
    honest = ap.token_offer(claimed_asset_value=100_000_000.0, weight=0.05)
    run = ap.token_check(honest, record=False)
    assert run.steps[0].result == "Supported by the filing"
    assert "concentration" not in " ".join(run.steps[2].detail).lower().split("she already")[0]


def test_steps_not_built_say_so():
    run = ap.client_review(record=False)
    assert any(s.status == "not-built" and s.agent == "Report Writer" for s in run.steps)
