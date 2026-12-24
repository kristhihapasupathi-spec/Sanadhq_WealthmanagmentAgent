"""Global holdings: the same rules, applied to filings that are not Aldar's.

UAE clients mostly hold global companies, and a leverage check that only
worked in dirhams, only on a printed EBITDA and only for a company with hybrid
notes could not look at any of them. Each widening below is held to the rules
that make SANAD worth trusting:

- **No conversion.** A dollar figure is never turned into dirhams, and an
  answer never mixes currencies. It is refused instead.
- **Derived means declared.** A US 10-K does not print EBITDA. Operating
  income plus depreciation and amortisation, both cited, is the standard
  derivation; the answer says it was derived and from what.
- **Missing is still not zero.** With no hybrid notes in evidence the answer
  is the accounting basis on reported debt, which needs no hybrid figure. The
  other bases are not offered, because they would need one.
"""

from decimal import Decimal

import pytest

from sanad.agents.analyst import Analyst, MissingEvidence
from sanad.agents.coordinator import unsupported_numbers
from sanad.agents.evidence import Fact, agree, normalised
from sanad.agents.router import answer
from sanad.agents.store import SqliteEvidenceStore

DOC = "acme-10k-2025.pdf"
PAGES = {
    40: "Total debt $ 12,500 million at December 31, 2025.",
    30: "Cash and cash equivalents $ 4,500 million.",
    28: "Operating income 9,000 for the year ended December 31, 2025.",
    33: "Depreciation and amortization 1,000 in fiscal 2025.",
}


def _fact(key, value, unit, page, quote, period="AT-2025-12-31", subject="acme"):
    return Fact(key=key, value=Decimal(value), unit=unit, period=period,
                subject=subject, doc=DOC, page=page, quote=quote,
                agent="filings-reader")


def _store(ebitda_printed=False, currency="USD"):
    s = SqliteEvidenceStore(":memory:")
    s.add(_fact("total_debt", "12500", f"{currency}_MN", 40, "Total debt $ 12,500 million"), PAGES)
    s.add(_fact("cash_and_cash_equivalents", "4500", "USD_MN", 30,
                "Cash and cash equivalents $ 4,500 million"), PAGES)
    s.add(_fact("operating_income", "9000", "USD_MN", 28, "Operating income 9,000",
                period="FY2025"), PAGES)
    s.add(_fact("depreciation_and_amortization", "1000", "USD_MN", 33,
                "Depreciation and amortization 1,000", period="FY2025"), PAGES)
    return s


def test_a_dollar_figure_is_scaled_but_stays_in_dollars():
    f = _fact("total_debt", "12500", "USD_MN", 40, "x")
    assert normalised(f) == ("USD", Decimal("12500000000"))


def test_dollars_and_dirhams_never_agree_however_close():
    usd = _fact("total_debt", "100", "USD_MN", 40, "x")
    aed = _fact("total_debt", "100", "AED_MN", 40, "x")
    assert not agree(usd, aed)


def test_leverage_in_dollars_with_ebitda_derived_and_declared():
    finding = Analyst(_store(), "acme").leverage(debt_period="AT-2025-12-31",
                                                 ebitda_period="FY2025")
    # net debt 12,500 - 4,500 = 8,000; EBITDA 9,000 + 1,000 = 10,000
    assert finding.value == Decimal("0.80")
    assert "derived" in finding.note.lower() and "depreciation" in finding.note.lower()
    keys = {c.key for c in finding.inputs}
    assert {"total_debt", "cash_and_cash_equivalents", "operating_income",
            "depreciation_and_amortization"} <= keys


def test_without_hybrid_notes_only_the_accounting_basis_is_offered():
    spread = answer(_store(), "acme", "corporate-leverage")
    assert set(spread.findings) == {"as_debt"}
    assert "hybrid" in spread.headline.note.lower()


def test_an_answer_never_mixes_currencies():
    with pytest.raises(MissingEvidence, match="currenc"):
        Analyst(_store(currency="AED"), "acme").leverage(
            debt_period="AT-2025-12-31", ebitda_period="FY2025")


def test_no_ebitda_and_no_parts_to_derive_it_is_a_refusal():
    s = SqliteEvidenceStore(":memory:")
    s.add(_fact("total_debt", "12500", "USD_MN", 40, "Total debt $ 12,500 million"), PAGES)
    s.add(_fact("cash_and_cash_equivalents", "4500", "USD_MN", 30,
                "Cash and cash equivalents $ 4,500 million"), PAGES)
    s.add(_fact("operating_income", "9000", "USD_MN", 28, "Operating income 9,000",
                period="FY2025"), PAGES)
    with pytest.raises(MissingEvidence, match="ebitda|depreciation"):
        Analyst(s, "acme").leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025")


def test_the_publish_gate_accepts_a_dollar_rounding_and_blocks_an_altered_digit():
    s = _store()
    assert unsupported_numbers("Acme's debt is 12.5 billion.", s, subject="acme") == []
    assert unsupported_numbers("Acme's debt is 12.6 billion.", s, subject="acme") == [Decimal("12.6")]


def _split_store():
    """A balance sheet that prints its debt in parts and no total."""
    pages = dict(PAGES)
    pages[41] = ("Short-term debt 999. Current portion of long-term debt 2,999. "
                 "Long-term debt 40,152.")
    s = SqliteEvidenceStore(":memory:")
    for key, value, quote in (("short_term_debt", "999", "Short-term debt 999"),
                              ("current_portion_of_long_term_debt", "2999",
                               "Current portion of long-term debt 2,999"),
                              ("long_term_debt", "40152", "Long-term debt 40,152")):
        s.add(_fact(key, value, "USD_MN", 41, quote), pages)
    s.add(_fact("cash_and_cash_equivalents", "4500", "USD_MN", 30,
                "Cash and cash equivalents $ 4,500 million"), pages)
    s.add(_fact("operating_income", "9000", "USD_MN", 28, "Operating income 9,000",
                period="FY2025"), pages)
    s.add(_fact("depreciation_and_amortization", "1000", "USD_MN", 33,
                "Depreciation and amortization 1,000", period="FY2025"), pages)
    return s


def test_total_debt_is_derived_from_its_cited_lines_when_no_total_is_printed():
    finding = Analyst(_split_store(), "acme").leverage(debt_period="AT-2025-12-31",
                                                       ebitda_period="FY2025")
    # (999 + 2,999 + 40,152 - 4,500) / 10,000 = 3.965 -> 3.97
    assert finding.value == Decimal("3.97")
    assert "debt lines" in finding.note
    keys = {c.key for c in finding.inputs}
    assert {"short_term_debt", "current_portion_of_long_term_debt", "long_term_debt"} <= keys


def test_without_long_term_debt_the_parts_are_not_enough():
    s = SqliteEvidenceStore(":memory:")
    s.add(_fact("short_term_debt", "999", "USD_MN", 40, "Total debt $ 12,500 million"), PAGES)
    s.add(_fact("cash_and_cash_equivalents", "4500", "USD_MN", 30,
                "Cash and cash equivalents $ 4,500 million"), PAGES)
    with pytest.raises(MissingEvidence, match="total_debt"):
        Analyst(s, "acme").net_debt_on("as_debt", period="AT-2025-12-31")


# -- the publish gate, on what a global answer needs ------------------------
from sanad.agents.coordinator import publish_gate  # noqa: E402

TAX = {51: "Deferred income taxes 2,835", 52: "Deferred income taxes (7,056)"}


def _disputed_store():
    s = _store()
    s.add(_fact("deferred_income_taxes", "2835", "USD_MN", 51,
                "Deferred income taxes 2,835", period="FY2025"), TAX)
    s.add(_fact("deferred_income_taxes", "-7056", "USD_MN", 52,
                "Deferred income taxes (7,056)", period="FY2025"), TAX)
    assert s.conflicts()
    return s


def test_a_dispute_the_answer_does_not_use_does_not_block_it():
    s = _disputed_store()
    finding = Analyst(s, "acme").leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025")
    verdict = publish_gate("Acme net debt to EBITDA is 0.80x.", s, subject="acme",
                           derived=[finding.value], inputs=finding.inputs)
    assert verdict.allowed, verdict.reasons


def test_a_dispute_with_no_inputs_named_still_blocks_as_before():
    verdict = publish_gate("Acme net debt to EBITDA is 0.80x.", _disputed_store(),
                           subject="acme", derived=[Decimal("0.80")])
    assert not verdict.allowed


def test_a_dispute_on_an_input_blocks():
    s = _disputed_store()
    finding = Analyst(s, "acme").leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025")
    tax = [f for f in s.all() if f.key == "deferred_income_taxes"]
    from sanad.agents.analyst import Citation
    verdict = publish_gate("Acme net debt to EBITDA is 0.80x.", s, subject="acme",
                           derived=[finding.value],
                           inputs=list(finding.inputs) + [Citation.of(tax[0])])
    assert not verdict.allowed


def test_a_negative_ratio_passes_and_its_sign_cannot_be_flipped():
    s = _store()
    assert publish_gate("Acme net debt to EBITDA is -0.16x.", s, subject="acme",
                        derived=[Decimal("-0.16")]).allowed
    assert not publish_gate("Acme net debt to EBITDA is 0.16x.", s, subject="acme",
                            derived=[Decimal("-0.16")]).allowed


def test_a_debt_line_printed_as_a_deduction_is_still_counted_as_debt():
    """Amazon's note: 'Less: current portion of long-term debt (2,748)'."""
    pages = dict(PAGES)
    pages[41] = ("Short-term debt 999. Less: current portion of long-term debt "
                 "(2,999). Long-term debt 40,152.")
    s = SqliteEvidenceStore(":memory:")
    for key, value, quote in (("short_term_debt", "999", "Short-term debt 999"),
                              ("current_portion_of_long_term_debt", "-2999",
                               "Less: current portion of long-term debt (2,999)"),
                              ("long_term_debt", "40152", "Long-term debt 40,152")):
        s.add(_fact(key, value, "USD_MN", 41, quote), pages)
    s.add(_fact("cash_and_cash_equivalents", "4500", "USD_MN", 30,
                "Cash and cash equivalents $ 4,500 million"), pages)
    s.add(_fact("operating_income", "9000", "USD_MN", 28, "Operating income 9,000",
                period="FY2025"), pages)
    s.add(_fact("depreciation_and_amortization", "1000", "USD_MN", 33,
                "Depreciation and amortization 1,000", period="FY2025"), pages)
    finding = Analyst(s, "acme").leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025")
    assert finding.value == Decimal("3.97")
    assert "deduction" in finding.note
