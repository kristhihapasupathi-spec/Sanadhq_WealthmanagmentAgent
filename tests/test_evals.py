"""Scoring the answers, not just the code.

Five hundred unit tests prove the arithmetic is right. None of them answers the
question a judge will ask, which is whether the system gives the right answer
to a question a person would actually put to it. Those are different claims,
and a project that can only make the first one is asserting coverage and
calling it quality.

So this is a graded set of real questions against the real evidence store, and
the design decision that matters is this: **a correct refusal scores.**

A system that answers everything is not better than one that refuses what it
cannot support -- it is worse, and dangerously so, because the answers it
invents are indistinguishable from the ones it knows. So the set contains cases
whose expected outcome is a refusal naming a specific missing figure, and a
case that expects a refusal *fails* if the system produced an answer instead.

The two are scored separately and reported separately. A score that mixed them
would let fourteen easy refusals carry four real answers, and the headline
number would then say something flattering and untrue.
"""

import json
from decimal import Decimal

import pytest

from sanad.agents.evidence import Fact
from sanad.agents.store import SqliteEvidenceStore
from sanad.evals import (
    Case,
    EvalError,
    GOLDEN,
    load_cases,
    run_case,
    score,
)

AR = "dib-annual-report-2025.pdf"
PAGES = {
    204: ("Total CET 1 Capital 36,897,720 34,035,967 "
          "Total Additional Tier 1 Capital 7,346,000 10,100,750 "
          "Total Tier 2 Capital 2,106,086 2,925,424 "
          "Credit risk 272,839,586 234,033,891 "
          "Market risk 3,204,327 2,110,429 "
          "Operational risk 22,863,353 21,063,244 "
          "Capital adequacy ratio 15.5 18.3"),
}
THIS, LAST = "AT-2025-12-31", "AT-2024-12-31"


def _f(key, value, period, quote):
    return Fact(key=key, value=Decimal(value), unit="AED_000", period=period,
                subject="abank", doc=AR, page=204, quote=quote,
                agent="filings-reader")


@pytest.fixture
def store():
    s = SqliteEvidenceStore(":memory:")
    for key, value, period, quote in [
        ("total_cet1_capital", "36897720", THIS, "Total CET 1 Capital 36,897,720"),
        ("total_cet1_capital", "34035967", LAST, "34,035,967"),
        ("total_additional_tier1_capital", "7346000", THIS,
         "Total Additional Tier 1 Capital 7,346,000"),
        ("total_additional_tier1_capital", "10100750", LAST, "10,100,750"),
        ("total_tier2_capital", "2106086", THIS, "Total Tier 2 Capital 2,106,086"),
        ("total_tier2_capital", "2925424", LAST, "2,925,424"),
        ("rwa_credit_risk", "272839586", THIS, "Credit risk 272,839,586"),
        ("rwa_credit_risk", "234033891", LAST, "234,033,891"),
        ("rwa_market_risk", "3204327", THIS, "Market risk 3,204,327"),
        ("rwa_market_risk", "2110429", LAST, "2,110,429"),
        ("rwa_operational_risk", "22863353", THIS, "Operational risk 22,863,353"),
        ("rwa_operational_risk", "21063244", LAST, "21,063,244"),
    ]:
        s.add(_f(key, value, period, quote), PAGES)
    return s


def case(**kw):
    base = dict(id="c1", subject="abank", analysis="bank-capital-rebuild",
                outcome="answer", question="Does the ratio follow from its parts?")
    base.update(kw)
    return Case(**base)


# -------------------------------------------------------- grading an answer
def test_an_answer_case_passes_when_the_claim_says_what_it_should(store):
    r = run_case(store, case(claim_contains=["15.51", "page 204"]))
    assert r.passed
    assert r.outcome == "answer"


def test_an_answer_case_fails_when_a_figure_is_wrong(store):
    """The mutation: a wrong expectation must fail, or the grader grades nothing."""
    r = run_case(store, case(claim_contains=["99.99"]))
    assert not r.passed
    assert "99.99" in r.detail


def test_an_answer_case_can_require_a_minimum_number_of_citations(store):
    assert run_case(store, case(cites_at_least=6)).passed
    assert not run_case(store, case(cites_at_least=99)).passed


def test_an_answer_case_can_require_the_publish_gate_to_allow_it(store):
    r = run_case(store, case(gate="ALLOWED"))
    assert r.passed
    assert r.gate == "ALLOWED"


def test_an_answer_case_fails_when_the_gate_blocks_but_was_expected_to_allow(store):
    """Scored against the gate's real verdict, not against hope."""
    r = run_case(store, case(gate="BLOCKED"))
    assert not r.passed


# ------------------------------------------------------- grading a refusal
def test_a_refusal_case_passes_when_the_refusal_names_the_missing_figure(store):
    r = run_case(store, case(id="c2", analysis="bank-capital-headroom",
                             outcome="refusal",
                             refusal_names=["cbuae_minimum_car"]))
    assert r.passed
    assert r.outcome == "refusal"


def test_a_refusal_case_fails_when_the_system_answered_instead(store):
    """The case this set exists for: answering what should be refused is a failure.

    Without this, a system that invented a capital ratio out of five components
    and a guess would score the same as one that refused. It is the only
    scoring rule here that cannot be compromised.
    """
    r = run_case(store, case(id="c3", outcome="refusal",
                             refusal_names=["total_tier2_capital"]))
    assert not r.passed
    assert "answered" in r.detail.lower()


def test_a_refusal_case_fails_when_it_refuses_for_the_wrong_reason(store):
    r = run_case(store, case(id="c4", analysis="bank-capital-headroom",
                             outcome="refusal",
                             refusal_names=["something_nobody_mentioned"]))
    assert not r.passed


# -------------------------------------------------------------- the schema
def test_a_case_naming_an_analysis_that_does_not_exist_is_an_error(store):
    with pytest.raises(EvalError):
        run_case(store, case(analysis="crystal-ball"))


def test_a_case_must_say_which_outcome_it_expects():
    with pytest.raises(EvalError):
        Case(id="x", subject="a", analysis="bank-capital-rebuild",
             outcome="maybe", question="?")


def test_a_refusal_case_must_say_what_the_refusal_should_name():
    with pytest.raises(EvalError):
        Case(id="x", subject="a", analysis="bank-capital-rebuild",
             outcome="refusal", question="?")


# --------------------------------------------------------------- the score
def test_answers_and_refusals_are_scored_separately(store):
    """A headline that mixed them would let easy refusals carry the real answers."""
    results = [
        run_case(store, case(id="a1", claim_contains=["15.51"])),
        run_case(store, case(id="a2", claim_contains=["99.99"])),
        run_case(store, case(id="r1", analysis="bank-capital-headroom",
                             outcome="refusal",
                             refusal_names=["cbuae_minimum_car"])),
    ]
    s = score(results)
    assert s["answers"] == {"passed": 1, "total": 2}
    assert s["refusals"] == {"passed": 1, "total": 1}
    assert s["passed"] == 2 and s["total"] == 3


def test_the_score_names_every_case_that_failed(store):
    s = score([run_case(store, case(id="a2", claim_contains=["99.99"]))])
    assert s["failed"] == ["a2"]


# ------------------------------------------------- the real set, real store
def test_the_golden_file_is_well_formed():
    cases = load_cases(GOLDEN)
    assert len(cases) >= 15
    assert len({c.id for c in cases}) == len(cases)
    for c in cases:
        assert c.question.endswith("?")


def test_the_golden_set_covers_both_outcomes():
    cases = load_cases(GOLDEN)
    outcomes = {c.outcome for c in cases}
    assert outcomes == {"answer", "refusal"}


def test_the_golden_set_covers_more_than_one_subject():
    assert len({c.subject for c in load_cases(GOLDEN)}) >= 3


@pytest.mark.skipif(
    not __import__("pathlib").Path("data/evidence/sanad.db").exists(),
    reason="the real evidence store is not present",
)
def test_the_whole_golden_set_passes_against_the_real_store():
    """The claim the pitch is allowed to make, checked here rather than asserted."""
    store = SqliteEvidenceStore("data/evidence/sanad.db")
    results = [run_case(store, c) for c in load_cases(GOLDEN)]
    s = score(results)
    assert s["failed"] == [], s["failed"]
    assert s["passed"] == s["total"]


# ------------------------------------------------------------- the command
def test_the_eval_command_reports_both_fractions_and_the_notice(capsys):
    """`sanad eval` is the number the pitch is allowed to quote."""
    from sanad.cli import NOT_ADVICE, main

    code = main(["eval"])
    out = capsys.readouterr().out
    assert code == 0
    assert "answers" in out.lower()
    assert "refusals" in out.lower()
    assert NOT_ADVICE in out


def test_the_eval_command_fails_loudly_when_a_case_fails(capsys, tmp_path):
    """A failing set must not exit zero, or nobody notices it regressed."""
    import json

    from sanad.cli import main

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"cases": [{
        "id": "impossible", "subject": "dib",
        "analysis": "bank-capital-rebuild", "outcome": "answer",
        "question": "Is the ratio 99.99%?", "claim_contains": ["99.99"],
    }]}), encoding="utf-8")

    code = main(["eval", "--golden", str(bad)])
    out = capsys.readouterr().out
    assert code == 1
    assert "impossible" in out
