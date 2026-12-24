"""Gaps found by the orchestration audit of 24 Dec 2026, each pinned by a test.

1. The publish gate read every company's disputes, so one open disagreement
   about any issuer blocked every answer about all of them.
2. A dispute settled by document authority blocked publication for ever: the
   gate said "route the challenge", and routing it changed nothing.
3. The daily briefing printed a page budget it had made up, as if it were the
   ledger's.
"""

from decimal import Decimal

from sanad.agents.coordinator import evidence_sufficiency, publish_gate
from sanad.agents.evidence import Fact
from sanad.agents.store import SqliteEvidenceStore

PAGES = {1: "Total debt 100 and 120 and 140 and 25,187"}


def _f(value, subject="dev", doc="dev-annual-report-2025.pdf", key="total_debt"):
    return Fact(key=key, value=Decimal(value), unit="AED_MN", period="FY2025",
                subject=subject, doc=doc, page=1, quote="Total debt 100 and 120",
                agent="filings-reader")


def _store(*facts):
    s = SqliteEvidenceStore(":memory:")
    for f in facts:
        s.add(f, PAGES)
    return s


def test_another_companys_dispute_does_not_block_this_company():
    store = _store(_f("100", subject="other", doc="other-presentation.pdf"),
                   _f("120", subject="other", doc="other-q3-presentation.pdf"),
                   _f("25187", subject="aldar", doc="aldar-annual-report.pdf"))
    assert store.conflicts(), "the fixture must hold a live dispute"
    verdict = publish_gate("Total debt was 25,187 AED mn.", store, subject="aldar")
    assert verdict.allowed, verdict.reasons


def test_a_dispute_between_equal_documents_still_blocks_that_company():
    store = _store(_f("100", doc="dev-presentation.pdf"),
                   _f("120", doc="dev-q3-presentation.pdf"))
    verdict = publish_gate("Total debt was 100 AED mn.", store, subject="dev")
    assert not verdict.allowed
    assert "A person must choose" in verdict.reasons[0]


def test_a_dispute_settled_by_authority_lets_the_winning_figure_through():
    store = _store(_f("100", doc="dev-annual-report-2025.pdf"),
                   _f("120", doc="dev-presentation.pdf"))
    verdict = publish_gate("Total debt was 100 AED mn.", store, subject="dev")
    assert verdict.allowed, verdict.reasons


def test_a_dispute_settled_by_authority_still_blocks_the_losing_figure():
    store = _store(_f("100", doc="dev-annual-report-2025.pdf"),
                   _f("120", doc="dev-presentation.pdf"))
    verdict = publish_gate("Total debt was 120 AED mn.", store, subject="dev")
    assert not verdict.allowed
    assert "the figure that lost" in verdict.reasons[0]


def test_sufficiency_does_not_borrow_another_companys_figures():
    store = _store(_f("100", subject="other"))
    assert evidence_sufficiency(["total_debt"], "FY2025", store).ready
    assert not evidence_sufficiency(["total_debt"], "FY2025", store,
                                    subject="aldar").ready
