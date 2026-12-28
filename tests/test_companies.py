"""The Companies page's agents: profile, valuation and bank review.

Three layers are held in place. The calculators must return the right number,
and `None` where a number would print but mean nothing. The agents must select
and cite honestly: a cell nobody read stays empty, copies that disagree go to a
person, a bank is a bank because of what was read, and a person's assumptions
are never mistaken for evidence. And every answer must pass the publish gate.
"""

from decimal import Decimal as D
from pathlib import Path

import pytest

from sanad.agents.analyst import MissingEvidence
from sanad.agents.bankreview import REGULATION, bank_review
from sanad.agents.coordinator import publish_gate
from sanad.agents.evidence import Fact
from sanad.agents.profile import DERIVED, DISPUTED, MISSING, NOT_APPLICABLE, company_profile
from sanad.agents.router import ANALYSES, available
from sanad.agents.store import SqliteEvidenceStore
from sanad.agents.valuer import BLOCKED, CALCULATED, market_multiples, peers, valuation
from sanad.calc import bank as bank_calc
from sanad.calc import health as calc
from sanad.calc import valuation as v

DOC = "acme-annual-report-2025.pdf"
DB = Path("data/evidence/sanad.db")
real = pytest.mark.skipif(not DB.exists(), reason="the evidence store is not present")


# ════════════════════════════════════════════════════════════ calculators
def test_compound_growth():
    assert calc.cagr(100, 121, 2) == D("10.0")
    assert calc.cagr(100, 100, 3) == D("0.0")


def test_compound_growth_from_a_loss_or_over_no_time_is_unknown():
    assert calc.cagr(-10, 100, 2) is None
    assert calc.cagr(100, -5, 2) is None
    assert calc.cagr(100, 120, 0) is None


def test_price_multiples_and_their_meaningless_cases():
    assert v.price_to_earnings(D("8.70"), D("0.96")) == D("9.06")
    assert v.price_to_earnings(10, 0) is None
    assert v.price_to_earnings(10, -1) is None
    assert v.price_to_book(150, 100) == D("1.50")
    assert v.price_to_book(150, -100) is None
    assert v.ev_to_ebitda(1000, 100) == D("10.00")
    assert v.ev_to_ebitda(1000, -5) is None
    assert v.dividend_yield(D("0.205"), D("8.70")) == D("2.4")


def test_a_median_is_not_an_average_and_ignores_unknowns():
    assert v.median([1, 2, 100]) == D(2)
    assert v.median([1, 3]) == D(2)
    assert v.median([None, 4]) == D(4)
    assert v.median([]) is None


def test_dcf_by_hand():
    """One year at 10% growth, 10% discount, 0% terminal growth, from 100.

    Year 1 flow 110, worth 100 today. Terminal 110 / 0.10 = 1100, worth 1000.
    Enterprise value 1100; less net debt of 100 leaves 1000.
    """
    a = v.DcfAssumptions([D("0.10")], D("0.10"), D("0"))
    r = v.dcf(100, a, net_debt=100)
    assert r.cash_flows == (D("110.0"),)
    assert r.present_values[0] == D("100")
    assert r.terminal_value == D("1100")
    assert r.enterprise_value.quantize(D(1)) == D(1100)
    assert r.equity_value.quantize(D(1)) == D(1000)
    assert r.terminal_share_pct == D("90.9")


def test_dcf_refuses_terminal_growth_at_or_above_the_discount_rate():
    with pytest.raises(v.DcfError):
        v.DcfAssumptions([D("0.05")], D("0.08"), D("0.08"))


def test_dcf_refuses_a_negative_cash_flow_rather_than_valuing_it():
    with pytest.raises(v.DcfError):
        v.dcf(-50, v.DcfAssumptions([D("0.05")], D("0.10"), D("0.02")))


def test_scenarios_move_growth_and_discount_in_opposite_directions():
    down, base, up = v.scenarios(v.DcfAssumptions([D("0.05")] * 2, D("0.10"), D("0.02")), D("0.02"), D("0.01"))
    assert (down.name, base.name, up.name) == ("downside", "base", "upside")
    assert up.growth == (D("0.07"), D("0.07")) and up.discount_rate == D("0.09")
    assert down.growth == (D("0.03"), D("0.03")) and down.discount_rate == D("0.11")
    assert v.dcf(100, down).equity_value < v.dcf(100, base).equity_value < v.dcf(100, up).equity_value


def test_sensitivity_leaves_an_impossible_cell_empty_not_infinite():
    a = v.DcfAssumptions([D("0.05")], D("0.08"), D("0.02"))
    grid = v.sensitivity(100, a, [D("0.06"), D("0.08")], [D("0.02"), D("0.06")])
    assert grid[0][1][1] is None           # 6% terminal growth at a 6% discount rate
    assert grid[1][1][0] is not None


def test_bank_ratios():
    assert bank_calc.loan_to_deposit(85, 100) == D("85.0")
    assert bank_calc.loan_to_deposit(85, 0) is None
    assert bank_calc.cost_of_risk(5, 400, 600) == D("1.00")
    assert bank_calc.points_over(D("14.4"), D("11.07")) == D("3.33")
    assert bank_calc.points_over(D("10"), D("11.07")) == D("-1.07")


# ════════════════════════════════════════════════════════════ fixtures
def _add(store, subject, key, value, unit, period, page=1, doc=DOC):
    quote = f"{key.replace('_', ' ')} {value}"
    store.add(Fact(key=key, value=D(value), unit=unit, period=period, doc=doc, page=page,
                   quote=quote, agent="filings-reader", subject=subject), {page: quote})


def _company(store, subject="acme", price=True):
    rows = [
        ("total_revenue", "1100", "AED_MN", "FY2025"), ("total_revenue", "1000", "AED_MN", "FY2024"),
        ("total_revenue", "900", "AED_MN", "FY2023"),
        ("net_income", "110", "AED_MN", "FY2025"), ("net_income", "100", "AED_MN", "FY2024"),
        ("net_profit_attributable_to_equity_holders", "100", "AED_MN", "FY2025"),
        ("ebitda", "220", "AED_MN", "FY2025"),
        ("basic_eps", "1.00", "AED", "FY2025"),
        ("total_debt", "400", "AED_MN", "AT-2025-12-31"),
        ("cash_and_cash_equivalents", "150", "AED_MN", "AT-2025-12-31"),
        ("total_equity", "800", "AED_MN", "AT-2025-12-31"), ("total_equity", "700", "AED_MN", "AT-2024-12-31"),
        ("equity_attributable_to_owners", "750", "AED_MN", "AT-2025-12-31"),
        ("total_assets", "2000", "AED_MN", "AT-2025-12-31"),
        ("net_cash_from_operating_activities", "300", "AED_MN", "FY2025"),
        ("capital_expenditure", "-100", "AED_MN", "FY2025"),
    ]
    if price:
        rows += [("closing_share_price", "12.00", "AED", "AT-2025-12-31"),
                 ("market_cap", "1.2", "AED_BN", "AT-2025-12-31"),
                 ("dividend_per_share", "0.60", "AED", "FY2025")]
    for i, (k, val, unit, period) in enumerate(rows):
        _add(store, subject, k, val, unit, period, page=10 + i)


def _bank(store, subject="bankco"):
    rows = [
        ("cet1_ratio", "13.0", "PERCENT", "AT-2025-12-31"),
        ("capital_adequacy_ratio", "16.0", "PERCENT", "AT-2025-12-31"),
        ("cbuae_minimum_cet1_ratio", "11.0", "PERCENT", "AT-2025-12-31"),
        ("cbuae_minimum_car", "14.5", "PERCENT", "AT-2025-12-31"),
        ("liquidity_coverage_ratio", "95", "PERCENT", "AT-2025-12-31"),
        ("npl_ratio", "3.0", "PERCENT", "FY2025"),
        ("customer_deposits", "800", "AED_BN", "AT-2025-12-31"),
        ("loans_and_advances", "640", "AED_BN", "AT-2025-12-31"),
        ("loans_and_advances", "560", "AED_BN", "AT-2024-12-31"),
        ("impairment_charge_net", "6", "AED_BN", "FY2025"),
        ("net_profit_total", "20", "AED_BN", "FY2025"),
        ("total_assets", "1100", "AED_BN", "AT-2025-12-31"),
    ]
    for i, (k, val, unit, period) in enumerate(rows):
        _add(store, subject, k, val, unit, period, page=40 + i, doc="bankco-annual-report-2025.pdf")


@pytest.fixture
def store():
    s = SqliteEvidenceStore(":memory:")
    _company(s)
    _bank(s)
    return s


# ════════════════════════════════════════════════════════════ profile
def test_the_profile_shows_each_year_read_and_cites_every_value(store):
    p = company_profile(store, "acme")
    assert p.years == [2023, 2024, 2025]
    assert p.cell("revenue", 2025).said == "AED 1,100.0 mn"
    for c in p.cells.values():
        if c.amount is not None:
            assert c.inputs, f"{c.line} {c.year} has a value and no citation"


def test_a_cell_nobody_read_is_missing_not_zero(store):
    p = company_profile(store, "acme")
    c = p.cell("ebitda", 2024)
    assert c.status == MISSING and c.amount is None
    assert "not read" in c.reason


def test_free_cash_flow_is_calculated_and_marked_so(store):
    c = company_profile(store, "acme").cell("fcf", 2025)
    assert c.status == DERIVED
    assert c.said == "AED 200.0 mn"
    assert {i.key for i in c.inputs} == {"net_cash_from_operating_activities", "capital_expenditure"}


def test_growth_is_compound_between_the_first_and_last_year(store):
    g = next(x for x in company_profile(store, "acme").growth if x.line == "revenue")
    assert (g.first_year, g.last_year) == (2023, 2025)
    assert g.cagr == calc.cagr(900, 1100, 2)
    assert g.latest_yoy == D("10.0")


def test_two_documents_that_disagree_go_to_a_person():
    s = SqliteEvidenceStore(":memory:")
    _company(s)
    _add(s, "acme", "total_revenue", "1150", "AED_MN", "FY2025", page=99, doc="acme-results-deck-2025.pdf")
    c = company_profile(s, "acme").cell("revenue", 2025)
    assert c.status == DISPUTED and c.amount is None
    assert len(c.inputs) == 2 and "person" in c.reason


def test_debt_is_added_from_its_parts_only_when_the_parts_are_whole():
    s = SqliteEvidenceStore(":memory:")
    _add(s, "co", "total_revenue", "100", "USD_MN", "FY2025")
    _add(s, "co", "short_term_borrowings", "10", "USD_MN", "AT-2025-12-31", page=2)
    _add(s, "co", "long_term_debt", "90", "USD_MN", "AT-2025-12-31", page=3)
    c = company_profile(s, "co").cell("total_debt", 2025)
    assert c.status == DERIVED and c.said == "USD 100.0 mn"


def test_a_part_printed_as_a_deduction_is_not_added():
    """"Less: current portion (5,017)" inside a debt note would understate the total."""
    s = SqliteEvidenceStore(":memory:")
    _add(s, "co", "total_revenue", "100", "USD_MN", "FY2025")
    _add(s, "co", "current_portion_of_long_term_debt", "-5", "USD_MN", "AT-2025-12-31", page=2)
    _add(s, "co", "long_term_debt", "90", "USD_MN", "AT-2025-12-31", page=3)
    c = company_profile(s, "co").cell("total_debt", 2025)
    assert c.status == MISSING and c.amount is None


def test_a_bank_gets_no_corporate_debt_lines(store):
    p = company_profile(store, "bankco")
    assert p.is_bank
    assert p.cell("total_debt", 2025).status == NOT_APPLICABLE
    assert "revenue" not in {l.id for l in p.lines}
    assert "deposits" in {l.id for l in p.lines}


def test_a_company_with_nothing_read_is_refused():
    with pytest.raises(MissingEvidence):
        company_profile(SqliteEvidenceStore(":memory:"), "nobody")


def test_the_profile_passes_the_publish_gate(store):
    p = company_profile(store, "acme")
    claim = "; ".join(f"{c.line} {c.year} {c.said}" for c in p.cells.values() if c.said)
    assert publish_gate(claim, store, "acme", derived=p.derived_values).allowed


# ════════════════════════════════════════════════════════════ valuation
def test_multiples_from_the_price_and_their_cross_check(store):
    val = valuation(store, "acme")
    assert val.multiple("pe").value == D("12.00")          # 12.00 / 1.00
    assert val.multiple("pe_mv").value == D("12.00")       # 1,200 mn / 100 mn
    assert val.multiple("pb").value == D("1.60")           # 1,200 / owners' 750, not total 800
    assert val.multiple("dy").value == D("5.0")


def test_ev_to_ebitda_is_blocked_without_lease_liabilities(store):
    m = valuation(store, "acme").multiple("ev_ebitda")
    assert m.status == BLOCKED and m.value is None
    assert "IFRS 16" in m.reason


def test_ev_to_ebitda_is_calculated_once_leases_are_read(store):
    _add(store, "acme", "lease_liabilities", "50", "AED_MN", "AT-2025-12-31", page=80)
    m = valuation(store, "acme").multiple("ev_ebitda")
    assert m.status == CALCULATED
    assert m.value == v.ev_to_ebitda(D(1200 + 400 - 150 + 50), 220)


def test_no_price_means_no_multiple_and_the_router_refuses():
    s = SqliteEvidenceStore(":memory:")
    _company(s, price=False)
    val = valuation(s, "acme")
    assert not val.calculated
    assert all("not read" in m.reason for m in val.multiples if m.id != "ev_ebitda")
    with pytest.raises(MissingEvidence):
        market_multiples(s, "acme")


def test_the_dcf_starts_from_the_cited_cash_flow_and_a_persons_assumptions(store):
    val = valuation(store, "acme")
    a = v.DcfAssumptions([D("0.05")] * 5, D("0.10"), D("0.02"))
    r = val.dcf(a)
    assert r.base_cash_flow == D(200_000_000)
    assert r.net_debt == D(250_000_000)
    assert r.assumptions is a


def test_a_bank_is_not_given_a_dcf(store):
    with pytest.raises(MissingEvidence, match="raw material"):
        valuation(store, "bankco").dcf(v.DcfAssumptions([D("0.05")], D("0.10"), D("0.02")))


def test_the_valuation_method_follows_the_evidence_not_the_name(store):
    assert valuation(store, "acme").kind == "company"
    assert valuation(store, "bankco").kind == "bank"
    _add(store, "acme", "investment_properties", "900", "AED_MN", "AT-2025-12-31", page=81)
    _add(store, "acme", "development_backlog", "300", "AED_MN", "AT-2025-12-31", page=82)
    assert valuation(store, "acme").kind == "property"


def test_one_property_line_does_not_make_a_property_company():
    """An airline that bought one building is still an airline."""
    s = SqliteEvidenceStore(":memory:")
    _company(s)
    _add(s, "acme", "additions_to_investment_property", "-5", "AED_MN", "FY2025", page=90)
    assert valuation(s, "acme").kind == "company"


def test_the_market_answer_passes_the_publish_gate(store):
    view = market_multiples(store, "acme")
    assert publish_gate(view.sentence(), store, "acme", derived=view.derived_values, inputs=view.inputs).allowed


def test_a_peer_median_needs_two_companies(store):
    _company(store, "other")
    rows, medians = peers(store)
    assert {r.subject for r in rows} >= {"acme", "other", "bankco"}
    assert medians["company"]["pe"] == D("12.0")
    assert medians["bank"]["pe"] is None


# ════════════════════════════════════════════════════════════ bank review
def test_the_bank_review_reads_each_measure_or_names_what_is_missing(store):
    r = bank_review(store, "bankco")
    assert r.metric("cet1").said == "13.0%"
    assert r.metric("cet1").floor == D("11.0") and r.metric("cet1").room == D("2.00")
    assert r.metric("nsfr").value is None and "not read" in r.metric("nsfr").reason
    assert r.metric("tier1").value is None


def test_loans_to_deposits_and_cost_of_risk_are_calculated_when_not_printed(store):
    r = bank_review(store, "bankco")
    assert r.metric("ldr").status == "derived" and r.metric("ldr").value == D("80.0")
    assert r.metric("cost_of_risk").value == D("1.00")        # 6 / average(560, 640)


def test_a_breach_is_flagged_only_against_a_cited_or_labelled_floor(store):
    r = bank_review(store, "bankco")
    lcr = r.metric("lcr")
    assert lcr.floor == D(100) and lcr.floor_source == REGULATION and lcr.room == D("-5.00")
    breaches = [f for f in r.flags if f.level == "breach"]
    assert [f.title for f in breaches] == ["Liquidity coverage ratio below its minimum"]


def test_a_capital_floor_nobody_read_is_never_assumed():
    s = SqliteEvidenceStore(":memory:")
    _add(s, "b", "cet1_ratio", "9.0", "PERCENT", "AT-2025-12-31")
    m = bank_review(s, "b").metric("cet1")
    assert m.floor is None and m.room is None
    assert "not read" in m.reason or "none is assumed" in m.reason


def test_a_company_is_not_reviewed_as_a_bank(store):
    with pytest.raises(MissingEvidence, match="it is a bank"):
        bank_review(store, "acme")


def test_issuing_a_sukuk_does_not_make_a_bank_islamic(store):
    _add(store, "bankco", "sukuk_payable", "10", "AED_BN", "AT-2025-12-31", page=90)
    assert not bank_review(store, "bankco").islamic
    _add(store, "bankco", "npf_ratio", "3.0", "PERCENT", "FY2025", page=91)
    _add(store, "bankco", "islamic_financing_and_investing_assets_net", "600", "AED_BN", "AT-2025-12-31", page=92)
    assert bank_review(store, "bankco").islamic


def test_the_bank_review_passes_the_publish_gate(store):
    r = bank_review(store, "bankco")
    assert publish_gate(r.sentence(), store, "bankco", derived=r.derived_values, inputs=r.inputs).allowed


# ════════════════════════════════════════════════════════════ the router
def test_the_new_analyses_are_offered_by_evidence(store):
    assert "market-multiples" in {a.id for a in available(store, "acme")}
    assert "bank-review" in {a.id for a in available(store, "bankco")}
    assert "bank-review" not in {a.id for a in available(store, "acme")}
    assert ANALYSES[-1].id == "business-health"


# ════════════════════════════════════════════════════════════ real filings
@real
def test_aldar_multiples_from_its_own_pages():
    s = SqliteEvidenceStore(str(DB))
    val = valuation(s, "aldar")
    assert val.multiple("pe").value == D("9.06")              # 8.70 / 0.96, presentation p5
    assert val.multiple("pe_mv").value == D("8.99")           # 68.42 bn / 7,611 mn
    assert val.multiple("pb").value == D("1.68")              # 68.42 bn / owners' 40,747 mn
    assert val.multiple("ev_ebitda").status == BLOCKED        # 2025 lease liabilities not read


@real
def test_dib_return_on_common_equity_excludes_tier1_sukuk_and_uses_audited_pages():
    s = SqliteEvidenceStore(str(DB))
    val = valuation(s, "dib")
    assert val.roe[0] == D("17.2")
    assert {c.doc for c in val.roe[1]} == {"dib-annual-report-2025.pdf"}
    r = bank_review(s, "dib")
    assert r.metric("return-on-equity").value == val.roe[0]   # one figure on both tabs
    assert r.metric("npl").said == "3.36%"


@real
def test_enbd_headroom_uses_the_floors_its_filing_states():
    r = bank_review(SqliteEvidenceStore(str(DB)), "enbd")
    assert r.metric("cet1").room == D("3.33")                 # 14.4 against 11.07
    assert not r.islamic


@real
def test_every_real_company_answer_passes_the_publish_gate():
    s = SqliteEvidenceStore(str(DB))
    for subject in sorted({t[0] for t in s.subjects()}):
        for build in (market_multiples, bank_review):
            try:
                view = build(s, subject)
            except MissingEvidence:
                continue
            verdict = publish_gate(view.sentence(), s, subject, derived=view.derived_values, inputs=view.inputs)
            assert verdict.allowed, (subject, build.__name__, verdict)


# ════════════════════════════════════════════════════════════ the page
PAGE = '''
import sys
sys.path.insert(0, %r)
from ui import theme
theme.inject()
from ui.views import companies
companies.render()
'''


@real
@pytest.mark.parametrize("subject", ["aldar", "microsoft", "dib", "enbd", "cbd"])
def test_the_companies_page_renders_for_every_kind_of_company(subject):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_string(PAGE % str(Path.cwd()), default_timeout=120)
    at.run()
    if subject != "aldar":
        at.selectbox[0].set_value(subject).run()
    assert not at.exception, [e.value for e in at.exception]
    text = " ".join(m.value for m in at.markdown)
    assert "Profile" in [t.label for t in at.tabs]
    assert "not read" in text or "calc" in text
