"""Describing cited pages and comparing look-alike documents and figures, without guessing."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from sanad import filings_view as fv
from sanad.agents.evidence import Fact

ROOT = Path(__file__).resolve().parents[1]


def F(key, value, unit="USD_MN", period="FY2025", doc="x-10k.pdf", page=2, subject="x", note="", quote="q"):
    return Fact(key=key, value=Decimal(value), unit=unit, period=period, doc=doc, page=page, quote=quote,
                agent="filings-reader", note=note, subject=subject)


# ── reading pages ───────────────────────────────────────────────────────────
PAGES = [
    "ANNUAL REPORT\nContents\n1",
    "PART II\nItem 8\n10\nINCOME STATEMENTS\n(In millions, except per share amounts)\nYear Ended June 30, 2025 2024\nRevenue 100 90",
    "PART II\nItem 8\n11\nBALANCE SHEETS\n(In millions)\nJune 30, 2025 2024\nTotal assets 1,000 900",
    "PART II\nItem 8\n12\nNOTES TO FINANCIAL STATEMENTS\nNOTE 1 — ACCOUNTING POLICIES\ntext",
    "PART II\nItem 8\n13\nGoodwill\nGoodwill is tested for impairment annually.",
    "PART II\nItem 8\n14\nThe accompanying cash flows statement shows...\nnothing here",
]


def test_statements_are_named_from_the_heading():
    ix = fv.index_pages(PAGES, [2, 3, 4])
    assert ix[2].statement == fv.INCOME and ix[2].basis == "heading on the page"
    assert ix[3].statement == fv.BALANCE
    assert ix[4].statement == fv.NOTES
    assert "millions" in ix[2].unit.lower() and "June 30" in ix[2].period


def test_a_page_inside_the_notes_says_so_and_why():
    ix = fv.index_pages(PAGES, [5])
    assert ix[5].statement == fv.NOTES and "begin on PDF page 4" in ix[5].basis


def test_a_sentence_mentioning_a_statement_is_not_a_heading():
    assert fv.classify(["The accompanying cash flows statement shows totals"]) == (fv.UNKNOWN, "")
    assert fv.classify(["• DenizBank's results and financial position included"]) == (fv.UNKNOWN, "")
    assert fv.classify(["Statement of Financial Position 153"]) == (fv.UNKNOWN, "")


def test_comprehensive_income_is_not_read_as_the_income_statement():
    assert fv.classify(["CONSOLIDATED STATEMENT OF COMPREHENSIVE INCOME"])[0] == fv.COMPREHENSIVE


def test_arabic_headings():
    assert fv.classify(["بيان المركز المالي المرحلي الموجز الموحد للمجموعة"])[0] == fv.BALANCE
    assert fv.classify(["بيان التدفقات النقدية المرحلية"])[0] == fv.CASHFLOW


def test_printed_page_numbers_follow_the_document_offset():
    printed = fv.printed_numbers(PAGES)
    assert printed[2] == 10 and printed[3] == 11 and printed[6] == 14


def test_no_printed_number_is_invented():
    assert set(fv.printed_numbers(["a\nb", "c\nd", "e\nf"]).values()) == {None}


# ── readable figures ────────────────────────────────────────────────────────
@pytest.mark.parametrize("value,unit,said", [
    ("281724", "USD_MN", "USD 281.7 billion"),
    ("1234567", "AED_000", "AED 1.2 billion"),
    ("13.64", "USD", "USD 13.64"),
    ("14.4", "PERCENT", "14.4%"),
    ("2.3", "TIMES", "2.3x"),
    ("450", "AED_MN", "AED 450.0 million"),
])
def test_readable(value, unit, said):
    assert fv.readable(Decimal(value), unit) == said


def test_as_printed_keeps_the_filing_number():
    assert fv.as_printed(Decimal("281724"), "USD_MN") == "281,724 (USD millions)"


def test_period_words_use_the_page_period_and_never_guess_the_year_end():
    info = fv.PageInfo(1, 1, "", fv.INCOME, "", period="Year Ended June 30")
    assert fv.period_words("FY2025", info) == "financial year 2025 (year ended 30 Jun)"
    assert fv.period_words("FY2025") == "financial year 2025"
    assert fv.period_words("AT-2025-12-31") == "as at 31 Dec 2025"
    assert fv.period_words("9M-2026") == "9 months to date, 2026"


# ── comparisons ─────────────────────────────────────────────────────────────
def test_similar_documents_are_compared_on_evidence_not_names():
    facts = [F("cet1_ratio", "14.4", "PERCENT", doc="bank_fs_q3_english.pdf", subject="b"),
             F("cet1_ratio", "14.4", "PERCENT", doc="bank_fs_q3_arabic.pdf", subject="b"),
             F("total_assets", "900", doc="bank_fs_q3_english.pdf", subject="b")]
    index = {"bank_fs_q3_english.pdf": {"language": "English"}, "bank_fs_q3_arabic.pdf": {"language": "Arabic"}}
    [c] = fv.similar_documents(facts, index)
    text = " ".join(c.explanation)
    assert "1 figures appear in both: 1 agree, 0 differ" in text
    assert "not assumed" in text and "does not assume" in text


def test_different_values_in_two_documents_go_to_a_person():
    facts = [F("net_profit", "100", doc="a-deck.pdf"), F("net_profit", "110", doc="a-annual-report.pdf")]
    [c] = fv.similar_figures(facts, {})
    assert any("goes to a person" in r for r in c.reasons)


def test_look_alike_figures_are_explained_by_their_qualifiers():
    facts = [F("net_profit", "100"), F("net_profit_attributable_to_owners", "90")]
    [c] = fv.similar_figures(facts, {})
    assert any("attributable to the owners only" in r for r in c.reasons)
    assert any("not explained" in r for r in c.reasons)


def test_equal_figures_are_not_flagged():
    assert fv.similar_figures([F("net_income", "100", doc="a.pdf"), F("net_income", "100", doc="b.pdf")], {}) == []


def test_after_a_year_is_not_after_tax():
    facts = [F("debt_maturing_2031", "5"), F("debt_maturing_after_2031", "15")]
    assert fv.similar_figures(facts, {}) == []


# ── the committed index: Microsoft FY2025 ───────────────────────────────────
def test_microsoft_income_statement_is_described_from_the_index():
    index = fv.load(ROOT / "data/evidence/page-index.json")
    if "microsoft-10k-fy2025.pdf" not in index:
        pytest.skip("page index not built on this machine")
    f = F("total_revenue", "281724", doc="microsoft-10k-fy2025.pdf", page=49, subject="microsoft")
    d = fv.describe(f, index)
    assert d.statement == fv.INCOME and d.printed_page == 48 and d.value == "USD 281.7 billion"
    assert d.period == "financial year 2025 (year ended 30 Jun)"
    assert "PDF page 49, printed page 48" in d.where()
    assert fv.page(index, "microsoft-10k-fy2025.pdf", 51).statement == fv.BALANCE
    assert fv.page(index, "microsoft-10k-fy2025.pdf", 52).statement == fv.CASHFLOW


def test_every_cited_page_is_in_the_index():
    index = fv.load(ROOT / "data/evidence/page-index.json")
    if not index:
        pytest.skip("page index not built on this machine")
    from sanad.agents.store import SqliteEvidenceStore
    cited = {(f.doc, int(f.page)) for f in SqliteEvidenceStore(ROOT / "data/evidence/sanad.db").all()}
    missing = [c for c in cited if fv.page(index, *c) is None]
    assert not missing, f"run `python -m sanad pages`: {missing[:5]}"
