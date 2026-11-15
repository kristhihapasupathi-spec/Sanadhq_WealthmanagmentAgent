"""The command a judge will type first.

`sanad analyse <subject>` was one hardcoded question. Asked about a bank it
refused for want of a figure a bank does not have, which is a correct refusal
that looks exactly like a broken program. These tests cover the command through
the router, and they cover the thing LEGAL.md has required since it was written
and the code never did: every answer carries the notice that it is analysis and
not advice.

That notice is not decoration. Advising on financial products in the UAE is
regulated activity, and a document that states a leverage ratio for a listed
company without saying what it is and is not is the kind of output that makes
the distinction somebody else's problem.
"""

from decimal import Decimal

import pytest

from sanad.agents.evidence import Fact
from sanad.agents.store import SqliteEvidenceStore
from sanad.cli import NOT_ADVICE, main

AR = "dib-annual-report-2025.pdf"
ALDAR = "aldar-fy2025-results-presentation.pdf"

PAGES = {
    204: ("Common Equity Tier 1 capital 36,897,720 34,035,967 "
          "Additional Tier 1 capital 7,346,000 10,100,750 "
          "Tier 2 capital 2,106,086 2,925,424 "
          "Credit risk weighted assets 272,839,586 234,033,891 "
          "Market risk weighted assets 3,204,327 2,110,429 "
          "Operational risk weighted assets 22,863,353 21,063,244 "
          "Capital adequacy ratio 15.5 18.3"),
    13: ("Gross debt 25,187 of which subordinated hybrid notes 5.5 billion. "
         "Free unrestricted cash 14.2 billion. Net debt to adjusted EBITDA 1.0x."),
    21: "EBITDA 11,230 for the year.",
}

THIS, LAST = "AT-2025-12-31", "AT-2024-12-31"


def _f(key, value, unit, page, period, subject, doc, quote):
    return Fact(key=key, value=Decimal(value), unit=unit, period=period,
                subject=subject, doc=doc, page=page, quote=quote,
                agent="filings-reader")


@pytest.fixture
def db(tmp_path):
    """A store on disk with one bank and one developer in it."""
    path = tmp_path / "evidence.db"
    s = SqliteEvidenceStore(path)
    for key, value, period, quote in [
        ("total_cet1_capital", "36897720", THIS, "Common Equity Tier 1 capital 36,897,720"),
        ("total_cet1_capital", "34035967", LAST, "34,035,967"),
        ("total_additional_tier1_capital", "7346000", THIS, "Additional Tier 1 capital 7,346,000"),
        ("total_additional_tier1_capital", "10100750", LAST, "10,100,750"),
        ("total_tier2_capital", "2106086", THIS, "Tier 2 capital 2,106,086"),
        ("total_tier2_capital", "2925424", LAST, "2,925,424"),
        ("rwa_credit_risk", "272839586", THIS, "Credit risk weighted assets 272,839,586"),
        ("rwa_credit_risk", "234033891", LAST, "234,033,891"),
        ("rwa_market_risk", "3204327", THIS, "Market risk weighted assets 3,204,327"),
        ("rwa_market_risk", "2110429", LAST, "2,110,429"),
        ("rwa_operational_risk", "22863353", THIS, "Operational risk weighted assets 22,863,353"),
        ("rwa_operational_risk", "21063244", LAST, "21,063,244"),
    ]:
        s.add(_f(key, value, "AED_000", 204, period, "dib", AR, quote), PAGES)
    s.add(_f("capital_adequacy_ratio", "15.5", "PERCENT", 204, THIS, "dib", AR,
             "Capital adequacy ratio 15.5"), PAGES)

    s.add(_f("total_debt", "25187", "AED_MN", 13, THIS, "aldar", ALDAR,
             "Gross debt 25,187"), PAGES)
    s.add(_f("outstanding_subordinated_hybrid_notes", "5.5", "AED_BN", 13, THIS,
             "aldar", ALDAR, "subordinated hybrid notes 5.5 billion"), PAGES)
    s.add(_f("free_unrestricted_cash", "14.2", "AED_BN", 13, THIS, "aldar", ALDAR,
             "Free unrestricted cash 14.2 billion"), PAGES)
    s.add(_f("ebitda", "11230", "AED_MN", 21, "FY2025", "aldar", ALDAR,
             "EBITDA 11,230 for the year"), PAGES)
    return str(path)


def run(capsys, *args):
    code = main(["analyse", *args])
    return code, capsys.readouterr().out


# ------------------------------------------------------- the routed question
def test_analysing_a_bank_answers_a_bank_question(capsys, db):
    """The defect this fixes: the bank path is now reachable from the command line."""
    code, out = run(capsys, "dib", "--db", db)
    assert code == 0
    assert "15.51" in out
    assert "total_debt" not in out


def test_analysing_a_bank_shows_the_components_with_their_pages(capsys, db):
    code, out = run(capsys, "dib", "--db", db)
    assert "total_cet1_capital" in out
    assert "p204" in out


def test_analysing_a_developer_still_gives_the_leverage_spread(capsys, db):
    """The question that already worked must keep working, unchanged."""
    code, out = run(capsys, "aldar", "--db", db)
    assert code == 0
    assert "0.49" in out and "0.98" in out


def test_a_named_analysis_is_the_one_run(capsys, db):
    code, out = run(capsys, "dib", "--db", db, "--analysis", "bank-capital-change")
    assert code == 0
    assert "risk-weighted asset growth" in out


# ------------------------------------------------------------- the refusals
def test_asking_a_bank_the_corporate_question_lists_what_works(capsys, db):
    code, out = run(capsys, "dib", "--db", db, "--analysis", "corporate-leverage")
    assert code == 1
    assert "bank-capital-rebuild" in out


def test_an_unknown_subject_is_refused_without_a_traceback(capsys, db):
    code, out = run(capsys, "emaar", "--db", db)
    assert code == 1
    assert "no evidence" in out.lower()


def test_listing_shows_what_the_evidence_supports_and_what_it_lacks(capsys, db):
    code, out = run(capsys, "dib", "--db", db, "--list")
    assert code == 0
    assert "bank-capital-rebuild" in out
    assert "corporate-leverage" in out          # listed, with its reason
    assert "total_debt" in out


# -------------------------------------------------------------- the notice
def test_every_answer_carries_the_not_advice_notice(capsys, db):
    for subject in ("dib", "aldar"):
        _, out = run(capsys, subject, "--db", db)
        assert NOT_ADVICE in out


def test_the_notice_says_what_it_is_and_what_to_check(capsys, db):
    assert "not investment advice" in NOT_ADVICE
    assert "cited pages" in NOT_ADVICE


def test_a_refusal_also_carries_the_notice(capsys, db):
    """A refused run still printed figures from filings, so it still needs it."""
    _, out = run(capsys, "dib", "--db", db, "--analysis", "corporate-leverage")
    assert NOT_ADVICE in out


# ------------------------------------------------------------ the gate holds
def test_the_publish_gate_runs_on_the_routed_claim(capsys, db):
    code, out = run(capsys, "dib", "--db", db)
    assert "publish gate" in out
    assert "ALLOWED" in out or "BLOCKED" in out


# ------------------------------------------------------------ the client file
def test_the_client_command_shows_policy_versions_and_runs(capsys):
    """`--demo` reads the fictional file, because no real client file exists."""
    from sanad.cli import main

    code = main(["client", "--demo"])
    out = capsys.readouterr().out
    assert code == 0
    assert "FATIMA" in out
    assert "version 1" in out and "version 2" in out
    assert "superseded" in out.lower()


def test_the_client_command_says_so_when_no_file_exists(capsys, tmp_path):
    from sanad.cli import main

    code = main(["client", "--db", str(tmp_path / "nothing.db")])
    out = capsys.readouterr().out
    assert code == 1
    assert "--demo" in out
