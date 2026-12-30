"""Every skill declared, each either bound to an implementation or blocked.

Implementations are thin adapters: they take a fixture, call the calculator, and return
a result. The calculator holds the arithmetic; this layer holds the wiring.

The count is deliberately not written down here. It was "all 75 skills" for a
while after the registry held eighty-five, which is the small, ordinary way a
document starts lying about the system it describes. `sanad coverage` counts
them.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sanad.calc import (
    bank, debt, liquidity, portfolio, rules, sharia, tokenized, valuation,
)
from sanad.calc.money import D
from sanad.skills import fixtures as fx
from sanad.skills.registry import Blocker as B, S

# ════════════════════════════════════════════════ implementations (adapters)

def _maturity_wall(f=None):
    f = f or fx.developer()
    return debt.maturity_wall(f["obligations"], f["as_at"])

def _lease_analysis(f=None):
    f = f or fx.developer()
    nd = debt.net_debt(f["obligations"], f["cash"])
    return {"without_leases": nd.excluding_leases, "with_leases": nd.including_leases,
            "leases": nd.lease_liabilities, "at1_like": nd.at1_like}

def _rate_stress(f=None):
    f = f or fx.developer()
    return debt.rate_stress_test(f["obligations"], f["ebit"], f["as_at"])

def _covenants(f=None):
    f = f or fx.developer()
    cover = debt.interest_cover(f["ebit"], sum(o.annual_cost() for o in f["obligations"]))
    return debt.covenant_headroom(f["covenants"], {"interest_cover": cover})

def _bank_metrics(f=None):
    f = f or fx.bank()
    return debt.bank_funding_metrics(
        f["gross_financing"], f["deposits"], f["obligations"],
        cet1=f["cet1"], tier1=f["tier1"], total_capital=f["total_capital"],
        risk_weighted_assets=f["rwa"], non_performing=f["npf"])

def _at1_flag(f=None):
    f = f or fx.bank()
    at1 = [o for o in f["obligations"] if o.is_at1_like]
    return {"count": len(at1), "outstanding": sum((o.amount for o in at1), Decimal(0)),
            "instruments": [{"name": o.name, "first_call": o.first_call,
                             "cancellable": o.payments_cancellable} for o in at1]}

def _portfolio_wall(f=None):
    f = f or fx.client()
    return portfolio.portfolio_debt_wall(
        f["portfolio"], f["issuer_obligations"], f["issuer_ebit"],
        f["as_at"], funds=f["funds"])

def _look_through(f=None):
    f = f or fx.client()
    return portfolio.look_through(f["portfolio"], f["funds"], f["as_at"])

def _hidden_concentration(f=None):
    f = f or fx.client()
    return portfolio.hidden_concentration(
        f["portfolio"], f["funds"], f["profile"].single_issuer_limit, f["as_at"])

def _sharia_multi(f=None):
    f = f or fx.developer()
    return sharia.screen_all(f["sharia_inputs"])

def _lease_sensitivity(f=None):
    ms = _sharia_multi(f)
    return {"lease_sensitive": ms.lease_sensitive, "methods_disagree": ms.methods_disagree,
            "summary": ms.summary()}

def _threshold_warning(f=None):
    ms = _sharia_multi(f)
    return [{"method": r.methodology, "leases": r.leases_counted,
             "verdict": r.verdict.value, "distance": r.debt_test.distance,
             "near": r.near_threshold} for r in ms.results]

def _purification(f=None):
    f = f or fx.developer()
    return sharia.purification_amount(
        f["non_compliant_income"], f["shares_outstanding"], f["shares_held"], 12)

def _ifrs16_check(f=None):
    f = f or fx.developer()
    valuation.check_consistency(True, valuation.LeaseBasis.POST_IFRS16)
    try:
        valuation.check_consistency(False, valuation.LeaseBasis.POST_IFRS16)
        raise AssertionError("the mixed-basis pairing should have been blocked")
    except valuation.ConsistencyError as e:
        return {"correct_pairing": "accepted", "mixed_pairing": "blocked", "reason": str(e)}

def _ev_ebitda(f=None):
    f = f or fx.developer()
    return valuation.ev_ebitda(f["ev"], f["ebitda"])

def _operating_dcf(f=None):
    """A DCF on cited free cash flow with stated assumptions; refused for a bank."""
    a = valuation.DcfAssumptions([D("0.05")] * 5, D("0.10"), D("0.025"))
    down, base, up = (valuation.dcf(D(1000), s, D(200)) for s in valuation.scenarios(a, D("0.02"), D("0.01")))
    if not down.equity_value < base.equity_value < up.equity_value:
        raise AssertionError("scenarios are not ordered")
    try:
        valuation.DcfAssumptions([D("0.05")], D("0.03"), D("0.03"))
    except valuation.DcfError:
        pass
    else:
        raise AssertionError("terminal growth at the discount rate was accepted")
    return {"equity_value": base.equity_value, "terminal_share_pct": base.terminal_share_pct,
            "assumptions": "a person's, recorded as a decision"}

def _cost_of_capital(f=None):
    c = (f or fx.developer())["wacc"]
    return {"cost_of_equity": c.cost_of_equity, "wacc": c.wacc, "tax_rate": c.tax_rate}

def _bank_valuation(f=None):
    f = f or fx.bank()
    return {"justified_pb": valuation.justified_price_to_book(f["roe"], f["coe"], f["growth"]),
            "roe": D(f["roe"]), "cost_of_equity": D(f["coe"])}

def _days_to_exit(f=None):
    f = f or fx.client()
    return [liquidity.days_to_exit(v, adv).note for _, v, adv in f["liquidity_rows"]]

def _income_ladder(f=None):
    f = f or fx.client()
    return liquidity.income_ladder(f["opening_cash"], f["inflows"], f["outflows"])

def _fee_drag(f=None):
    f = f or fx.client()
    return liquidity.fee_drag(f["fund_value"], f["ter"], f["profile"].horizon_years or 10)

def _tracking_diff(f=None):
    f = f or fx.client()
    return liquidity.tracking_difference(f["fund_returns"], f["bench_returns"], f["ter"])

def _bond_analytics(f=None):
    f = f or fx.sukuk()
    return liquidity.bond_analytics(f["face"], f["rate"], f["years"])

def _spread_curve(f=None):
    f = f or fx.sukuk()
    return liquidity.spread_to_curve(f["instrument_yield"], f["years"], f["curve"])

def _ips_monitor(f=None):
    f = f or fx.client()
    return rules.run_rules(f["profile"], fx.evidence_for(f))

def _rule_setup(f=None):
    f = f or fx.client()
    p = f["profile"]
    active = [c for c, fn in rules.RULES.items()
              if fn(p, fx.evidence_for(f)).status is not rules.Status.UNKNOWN]
    return {"rules_defined": len(rules.RULES), "testable_now": len(active),
            "testable": active,
            "untestable": sorted(set(rules.RULES) - set(active))}


# ---------------------------------- agent-layer adapters (the Filings Reader,
# the Fact Checker and the Coordinator). These run against recorded real Aldar
# page-13 text, not invented numbers. Imports are local so the skill catalogue
# stays importable without the agent layer's dependencies.

def _store_with_recorded_facts():
    from sanad.agents.store import SqliteEvidenceStore
    store = SqliteEvidenceStore(":memory:")
    for fact in fx.aldar_facts():
        store.add(fact, fx.ALDAR_PAGES)
    return store


def _audited_second_source():
    """An illustrative audited source that restates gross debt.

    Aldar's 2025 audited statements were not published when this was written, so
    the second document here is a fixture. The skills that use it are real.
    """
    from sanad.agents.evidence import Fact
    pages = {220: "Note 24 Borrowings: total borrowings 25,500 (2025, restated)"}
    fact = Fact(key="total_debt", value=D("25500"), unit="AED_MN", period="FY2025",
                doc="aldar-annual-report-2025-illustrative.pdf", page=220,
                quote="total borrowings 25,500", agent="debt-detective",
                note="illustrative audited source")
    return fact, pages


def _read_statement_pdf(f=None):
    from sanad.agents.filings import FilingsReader
    from sanad.agents.llm import FakeModel
    out = FilingsReader(FakeModel([fx.aldar_recorded_reply()])).read_pages(
        fx.ALDAR_PAGES, doc=fx.ALDAR_DOC)
    if not out.facts:
        raise AssertionError("the reader extracted nothing from the recorded page")
    return {"verified": [fact.key for fact in out.facts],
            "refused": [r.reason for r in out.rejected],
            "model_calls": out.model_calls, "retries": out.retries}


def _cite_page(f=None):
    from dataclasses import replace
    from sanad.agents.evidence import CitationError, verify_citation
    good = fx.aldar_facts()[0]
    verify_citation(good, fx.ALDAR_PAGES)
    invented = replace(good, quote="Net profit after tax rose 36% to AED 8.8 billion")
    try:
        verify_citation(invented, fx.ALDAR_PAGES)
    except CitationError as exc:
        return {"verified": f"{good.key} on page {good.page} of {good.doc}",
                "refused_a_true_statement_quoted_from_the_wrong_page": str(exc)[:140]}
    raise AssertionError("an invented quote was accepted")


def _flag_low_confidence(f=None):
    from sanad.agents.filings import FilingsReader
    from sanad.agents.llm import FakeModel
    out = FilingsReader(FakeModel([fx.aldar_recorded_reply()])).read_pages(
        fx.ALDAR_PAGES, doc=fx.ALDAR_DOC)
    return {"kept": len(out.facts),
            "flagged": [{"key": r.key, "why": r.reason[:90]} for r in out.rejected],
            "refusal_rate": out.rejection_rate,
            "caveats_carried": [fact.note for fact in out.facts if fact.note]}


def _restatement_tracker(f=None):
    store = _store_with_recorded_facts()
    later, pages = _audited_second_source()
    store.add(later, pages)
    return {"restated": store.restated("total_debt", "FY2025"),
            "trail": [{"value": str(e.fact.value), "doc": e.fact.doc,
                       "page": e.fact.page, "stored_at": e.stored_at}
                      for e in store.history("total_debt", "FY2025")]}


def _route_challenge(f=None):
    from sanad.agents.coordinator import route_challenge
    from sanad.agents.evidence import Conflict
    presentation = fx.aldar_facts()[0]
    audited, _ = _audited_second_source()
    r = route_challenge(Conflict("total_debt", "FY2025", [presentation, audited]))
    if r.winner is None or r.winner.value != D("25500"):
        raise AssertionError("the audited source did not win the challenge")
    return {"rule": r.rule, "escalated": r.escalated,
            "winner": f"{r.winner.value} {r.winner.unit} ({r.winner.agent})",
            "set_aside": [f"{x.value} {x.unit} ({x.agent})" for x in r.losers],
            "reason": r.reason}


def _publish_gate(f=None):
    from sanad.agents.coordinator import publish_gate
    store = _store_with_recorded_facts()
    supported = "Gross debt stands at 25,187 AED mn (page 13)."
    invented = "Gross debt stands at 25,187 AED mn and lease liabilities add 4,100."
    allowed = publish_gate(supported, store)
    blocked = publish_gate(invented, store)
    if not allowed.allowed or blocked.allowed:
        raise AssertionError("the publish gate did not block an unsupported figure")
    return {"published": supported, "blocked": invented, "why": blocked.reasons}


def _unsupported_claim_detector(f=None):
    from sanad.agents.coordinator import unsupported_numbers
    store = _store_with_recorded_facts()
    claim = ("Gross debt is 25,187 AED mn, lease liabilities are 4,100 AED mn, "
             "and net debt is therefore 9,900 AED mn.")
    found = unsupported_numbers(claim, store)
    if [str(v) for v in found] != ["4100", "9900"]:
        raise AssertionError(f"detector found {found}, expected two invented figures")
    return {"claim": claim, "in_evidence": ["25187"],
            "not_in_evidence": [str(v) for v in found]}


def _recompute_metric(f=None):
    from sanad.agents.coordinator import recompute
    store = _store_with_recorded_facts()
    r = recompute(store, "FY2025", "net_debt",
                  formula=[("total_debt", 1), ("cash", -1)])
    if r.recomputed != D("3852000000"):
        raise AssertionError(f"net debt recomputed to {r.recomputed}")
    return {"recomputed_aed": str(r.recomputed), "derived_not_quoted": r.derived,
            "reported_in_filing": r.reported, "detail": r.detail}


def _consistency_check(f=None):
    from sanad.agents.evidence import Fact
    store = _store_with_recorded_facts()

    def bank_debt(value, unit, agent):
        return Fact(key="bank_debt", value=D(value), unit=unit, period="FY2025",
                    doc=fx.ALDAR_DOC, page=13, quote="Bank debt", agent=agent)

    store.add(bank_debt("11.1", "AED_BN", "filings-reader"), fx.ALDAR_PAGES)
    store.add(bank_debt("11100", "AED_MN", "debt-detective"), fx.ALDAR_PAGES)
    if store.conflicts():
        raise AssertionError("the same amount in two units was reported as a conflict")
    store.add(bank_debt("8.1", "AED_BN", "valuer"), fx.ALDAR_PAGES)
    live = store.conflicts()
    if len(live) != 1:
        raise AssertionError(f"expected one genuine disagreement, got {len(live)}")
    return {"unit_difference_flagged": False,
            "genuine_disagreement_flagged": True,
            "amounts_compared": [str(a) for a in live[0].amounts]}


def _evidence_sufficiency(f=None):
    from sanad.agents.coordinator import evidence_sufficiency
    store = _store_with_recorded_facts()
    needed = ["total_debt", "cash", "ebitda", "lease_liability"]
    s = evidence_sufficiency(needed, "FY2025", store)
    return {"needed": needed, "held": s.present, "missing": s.missing,
            "coverage": round(s.coverage, 2), "ready_to_answer": s.ready}


def _plan_investigation(f=None):
    """Rank a filing's pages for reading, without spending a model call."""
    from pathlib import Path
    from sanad.agents.scout import plan_investigation

    real = Path("data/filings/aldar/aldar-fy2025-results-presentation.pdf")
    if real.exists():
        from sanad.agents.pdfpages import read_pages
        pages, source = read_pages(real), real.name
    else:
        pages, source = dict(fx.ALDAR_PAGES), f"{fx.ALDAR_DOC} (page 13 fixture)"

    plan = plan_investigation(pages, budget=6)
    if not plan.pages:
        raise AssertionError("the scout planned nothing at all")
    return {"document": source, "pages_available": plan.considered,
            "pages_planned": plan.pages, "pages_skipped": plan.skipped,
            "model_calls_used_to_decide": 0,
            "why": [{"page": c.page, "score": c.score, "terms": c.terms[:5]}
                    for c in plan.reasons]}


def _stop_or_continue(f=None):
    """Decide whether reading more is worth the remaining quota."""
    import tempfile
    from pathlib import Path
    from sanad.agents.budget import Budget
    from sanad.agents.coordinator import evidence_sufficiency, stop_or_continue

    store = _store_with_recorded_facts()
    needed = ["total_debt", "cash", "ebitda", "lease_liability"]
    gaps = evidence_sufficiency(needed, "FY2025", store).missing

    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "ledger.jsonl"

        plenty = Budget(limit=100, path=ledger)
        plenty.charge(20, note="pages already read")
        d = stop_or_continue(plenty, missing=gaps, facts_last_pass=6, pages_left=30)
        out["with_budget_left"] = {"stop": d.stop, "complete": d.complete,
                                   "reason": d.reason}

        spent = Budget(limit=20, path=ledger)   # same ledger: 20 of 20 gone
        d2 = stop_or_continue(spent, missing=gaps, facts_last_pass=6, pages_left=30)
        out["with_budget_gone"] = {"stop": d2.stop, "complete": d2.complete,
                                   "reason": d2.reason}

    if out["with_budget_left"]["stop"] or not out["with_budget_gone"]["stop"]:
        raise AssertionError("the stop rule did not respond to the budget")
    if out["with_budget_gone"]["complete"]:
        raise AssertionError("a run that ran out of quota was reported complete")
    out["still_missing"] = gaps
    return out


def _leverage_store():
    """The real store when it exists, else the verified page-13 fixture.

    `sanad ingest` builds data/evidence/sanad.db from live runs. A fresh clone has
    no database, and a skill that only works on this machine is not a skill,
    so the fixture is the fallback and the result says which was used.
    """
    from pathlib import Path

    db = Path("data/evidence/sanad.db")
    if db.exists():
        from sanad.agents.store import SqliteEvidenceStore
        store = SqliteEvidenceStore(str(db))
        if store.count():
            return store, f"{db} ({store.count()} facts from live runs)"

    from sanad.agents.store import SqliteEvidenceStore
    store = SqliteEvidenceStore(":memory:")
    for fact in fx.aldar_leverage_facts():
        store.add(fact, fx.ALDAR_PAGES)
    return store, "verified page-13 fixture (no live database present)"


def _ratio_pack(f=None):
    """Net debt on every defensible treatment of the hybrid notes, all cited."""
    from sanad.agents.analyst import Analyst

    store, source = _leverage_store()
    spread = Analyst(store, subject="aldar").net_debt_across_bases(
        period="AT-2025-12-31")
    if spread["as_debt"].value <= spread["excluded"].value:
        raise AssertionError("counting the hybrid as debt did not raise net debt")

    return {
        "evidence": source,
        "net_debt_aed": {k: str(v.value) for k, v in spread.items()},
        "basis": {k: v.label for k, v in spread.items()},
        "cited_inputs": [f"{c.key} ({c.doc} p{c.page})"
                         for c in spread["as_debt"].inputs],
        "derived_not_quoted": True,
    }


def _issuer_credit_view(f=None):
    """The same company seen by a creditor and by a rating agency.

    The split is not rhetorical. Aldar states that its AED 5.5bn of hybrid
    notes are 100% debt in the accounts and carry 50% equity credit with the
    agencies. A creditor and an agency therefore read the same balance sheet
    to different numbers, and both are right.
    """
    from sanad.agents.analyst import Analyst

    store, source = _leverage_store()
    spread = Analyst(store, subject="aldar").net_debt_across_bases(
        period="AT-2025-12-31")

    creditor = spread["as_debt"].value
    agency = spread["equity_credit_50"].value
    equity_holder = spread["excluded"].value
    return {
        "evidence": source,
        "creditor_view_aed": str(creditor),
        "rating_agency_view_aed": str(agency),
        "subordinated_basis_aed": str(equity_holder),
        "gap_creditor_vs_agency_aed": str(creditor - agency),
        "why_they_differ": ("the hybrid notes are 100% debt for accounting and "
                            "carry 50% equity credit with the agencies, both "
                            "on the company's own record"),
        "cited_inputs": [f"{c.key} ({c.doc} p{c.page})"
                         for c in spread["as_debt"].inputs],
    }


def _daily_briefing(f=None):
    """What the evidence knows, what it is missing, and what it would cost."""
    import tempfile
    from pathlib import Path

    from sanad.agents.budget import Budget
    from sanad.agents.coordinator import evidence_sufficiency, stop_or_continue

    from sanad.agents.budget import DEFAULT_LEDGER

    store, source = _leverage_store()
    subject = "aldar"
    # Balance-sheet figures carry a date; EBITDA is a full-year figure. Asking
    # for both under one period would report EBITDA as missing when it is
    # simply filed against the year. Both are asked of Aldar alone: another
    # company's total debt does not answer a question about this one.
    at_date = ["total_debt", "free_unrestricted_cash",
               "outstanding_subordinated_hybrid_notes"]
    for_year = ["ebitda"]
    stock = evidence_sufficiency(at_date, "AT-2025-12-31", store, subject=subject)
    flow = evidence_sufficiency(for_year, "FY2025", store, subject=subject)
    missing = stock.missing + flow.missing
    held = len(stock.present) + len(flow.present)
    needed = at_date + for_year
    conflicts = [c for c in store.conflicts() if c.subject == subject]

    # The real ledger when there is one, read and never charged. A fresh clone
    # has none, and then the budget is said to be unknown rather than invented.
    if Path(DEFAULT_LEDGER).exists():
        budget = Budget(limit=100, path=DEFAULT_LEDGER)
        spend = budget.summary()
    else:
        budget, spend = None, "unknown: no page ledger on this machine"

    if missing:
        recommendation = "read more"
        why = (f"still missing {', '.join(missing)}. `sanad fill {subject}` "
               f"plans which pages to read and what they would cost.")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            b = budget or Budget(limit=100, path=Path(tmp) / "ledger.jsonl")
            decision = stop_or_continue(b, missing=[], facts_last_pass=0, pages_left=0)
        recommendation, why = "stop", decision.reason

    return {
        "subject": subject,
        "evidence": source,
        "facts_held": store.count(),
        "companies_covered": len({s for s, _, _ in store.subjects()}),
        "figures_needed": needed,
        "figures_missing": missing,
        "coverage": round(held / len(needed), 2),
        "unresolved_disagreements": len(conflicts),
        "budget": spend,
        "recommendation": recommendation,
        "why": why,
    }


def _bilingual_cross_check(f=None):
    """Compare the Arabic and English versions of one filing.

    A UAE listed company publishes its accounts twice, in two languages, and
    nobody reads both. Runs on the real Emirates NBD Q3 2026 pair when it is
    on disk; otherwise on a short fixture taken verbatim from those same two
    pages, so the skill still runs on a fresh clone.
    """
    from pathlib import Path
    from sanad.agents.bilingual import compare_documents, patterns

    AR = Path("data/filings/enbd/emirates_nbd_financial_statements_q3_2026_arabic.pdf")
    EN = Path("data/filings/enbd/emirates_nbd_financial_statements_q3_2026_english.pdf")
    if AR.exists() and EN.exists():
        from sanad.agents.pdfpages import read_pages
        ar, en = read_pages(str(AR)), read_pages(str(EN))
        source = "Emirates NBD Q3 2026 statements, Arabic and English"
    else:
        ar = {5: "مصروفات الفائدة (13.168 ) (11,537 ) (34,190 ) 21,496 18,673",
              6: "الأرباح للفترة 6.442 6,430 19.292 18,955"}
        en = {5: "Interest and similar expense (13,168) (11,537) (34,190) 21,496 18,673",
              6: "Profit for the period 6,442 6,430 19,292 18,955"}
        source = "fixture taken verbatim from those pages (the PDFs are not on this machine)"

    review = compare_documents(ar, en)
    pats = patterns(review)
    if not pats:
        raise AssertionError("the cross-check found nothing on a pair known to differ")
    sep = next((x for x in pats if x.kind == "separator"), None)
    if sep is None:
        raise AssertionError("the separator fault was not detected")
    return {
        "source": source,
        "pages_cross_checked": review.pages,
        "faults_found": len(pats),
        "headline": sep.headline,
        "instances": sep.count,
        "pages_affected": sep.pages[:12],
        "examples": [d.line() for d in sep.examples],
        "figures_in_one_version_only": {
            "arabic": len(review.of_kind("arabic_only")),
            "english": len(review.of_kind("english_only")),
        },
        "note": ("Reported as one fault, not one per instance: 156 lines is a "
                 "report nobody reads."),
    }


# ════════════════════════════════════════════════════════ FILINGS ROOM (10)
S("doc-classifier", "filings", "Filings Reader", "M", False,
  "Sorting the inbox by hand", blocker=B.NEEDS_FILING,
  note="The watcher classifies by file name; full classification needs the document text.")
S("read-statement-pdf", "filings", "Filings Reader", "M", False,
  "An analyst keying figures into a spreadsheet", run=_read_statement_pdf,
  note="Runs on a reply recorded from the real FY2025 run; the live path is "
       "python -m sanad read <pdf>.")
S("map-to-standard-fields", "filings", "Filings Reader", "M", False,
  "Learning each company's own line-item names", blocker=B.NEEDS_FILING)
S("bilingual-cross-check", "filings", "Filings Reader", "M", True,
  "Nobody — this check is simply not done today", run=_bilingual_cross_check,
  note="Found 156 figures in Emirates NBD's Arabic Q3 2026 statements written "
       "with a full stop where the English uses a thousands comma.")
S("xbrl-validate", "filings", "Filings Reader", "M", False,
  "Manual tie-out against the filed figures", blocker=B.NEEDS_FILING)
S("cite-page", "filings", "Filings Reader", "M", False,
  "Hunting for the page a number came from", run=_cite_page,
  note="The quote must be on the page cited, or the fact never reaches the "
       "calculator.")
S("flag-low-confidence", "filings", "Filings Reader", "M", False,
  "Silent extraction errors", run=_flag_low_confidence,
  note="Reports the refusal rate and the caveats carried, not only what was "
       "kept.")
S("restatement-tracker", "filings", "Filings Reader", "S", False,
  "Missing that last year's figure was restated", run=_restatement_tracker,
  note="Second source is an illustrative fixture: the 2025 audited statements "
       "were not published when this was written.")
S("prospectus-reader", "filings", "Filings Reader", "S", False,
  "Reading 200 pages of sukuk terms", blocker=B.NEEDS_LLM)
S("fund-factsheet-reader", "filings", "Filings Reader", "S", False,
  "Copying fund holdings by hand", blocker=B.NEEDS_LLM)

# ══════════════════════════════════════════════════════ BUSINESS HEALTH (7)
S("ratio-pack", "research", "Business Health Checker", "M", False,
  "The standard ratio sheet", run=_ratio_pack,
  note="Computed by fin.calc from cited facts; the hybrid basis is stated "
       "because it moves the answer twofold.")
S("cash-conversion-check", "research", "Business Health Checker", "M", False,
  "Spotting profit that never becomes cash", blocker=B.NOT_STARTED)
S("one-off-gain-detector", "research", "Business Health Checker", "M", False,
  "Being fooled by a bargain-purchase gain", blocker=B.NEEDS_LLM)
S("audit-opinion-reader", "research", "Business Health Checker", "S", False,
  "Skimming past a qualified opinion", blocker=B.NEEDS_LLM)
S("key-audit-matters", "research", "Business Health Checker", "S", False,
  "Ignoring what the auditor flagged", blocker=B.NEEDS_LLM)
S("related-party-scan", "research", "Business Health Checker", "S", False,
  "Reading note 30 properly", blocker=B.NEEDS_LLM)
S("government-exposure-check", "research", "Business Health Checker", "L", False,
  "Guessing at state-linked revenue", blocker=B.NEEDS_LLM)

# ═════════════════════════════════════════════════ DEBT & SUKUK (12) ⭐
S("maturity-wall", "research", "Debt & Sukuk Detective", "M", True,
  "Two days rebuilding a debt schedule from the notes", run=_maturity_wall)
S("lease-liability-analysis", "research", "Debt & Sukuk Detective", "M", False,
  "Deciding by hand how IFRS 16 changes net debt", run=_lease_analysis)
S("sukuk-tracker", "research", "Debt & Sukuk Detective", "M", False,
  "A spreadsheet of sukuk nobody updates", blocker=B.NEEDS_STORE)
S("rate-stress-test", "research", "Debt & Sukuk Detective", "M", True,
  "A scenario tab an analyst builds once and abandons", run=_rate_stress)
S("bank-funding-metrics", "research", "Debt & Sukuk Detective", "M", False,
  "Switching mental models for banks", run=_bank_metrics)
S("portfolio-debt-wall", "research", "Debt & Sukuk Detective", "M", True,
  "Nothing — no tool found aggregates this across a portfolio", run=_portfolio_wall)
S("covenant-headroom", "research", "Debt & Sukuk Detective", "S", False,
  "Reading covenant disclosure line by line", run=_covenants)
S("bond-analytics", "research", "Debt & Sukuk Detective", "S", False,
  "Yield and duration by hand", run=_bond_analytics,
  note="Runs at par without a price; a market yield needs licensed prices.")
S("prospectus-terms-reader", "research", "Debt & Sukuk Detective", "S", False,
  "Missing a call date or a cancellation clause", blocker=B.NEEDS_LLM)
S("at1-perpetual-flag", "research", "Debt & Sukuk Detective", "S", False,
  "Treating AT1 sukuk as ordinary debt", run=_at1_flag)
S("spread-vs-government-curve", "research", "Debt & Sukuk Detective", "S", False,
  "No local benchmark to compare against", run=_spread_curve)
S("issuer-credit-view", "research", "Debt & Sukuk Detective", "S", False,
  "Analysing a company's shares and its sukuk separately", run=_issuer_credit_view,
  note="A creditor and a rating agency read the same balance sheet to "
       "different net debt. Both views are cited.")

# ══════════════════════════════════════════════════════════ VALUER (9)
S("bank-valuation", "research", "Valuer", "M", False,
  "Running a DCF on a bank, which is wrong", run=_bank_valuation)
S("developer-nav", "research", "Valuer", "M", False,
  "A NAV build-up in Excel", blocker=B.NEEDS_FILING)
S("ifrs16-consistency-check", "research", "Valuer", "M", True,
  "A silent, common valuation error", run=_ifrs16_check)
S("uae-cost-of-capital", "research", "Valuer", "M", False,
  "Guessing the discount rate", run=_cost_of_capital)
S("equity-analysis", "research", "Valuer", "M", False,
  "ROE drivers, dividends, buybacks and dilution by hand", blocker=B.NOT_STARTED)
S("landlord-nav", "research", "Valuer", "S", False,
  "Valuing a landlord like a developer", blocker=B.NEEDS_TEMPLATE)
S("operating-dcf", "research", "Valuer", "S", False,
  "One DCF template used for every sector", run=_operating_dcf,
  note="Cited free cash flow, a person's growth and rates, scenarios and a sensitivity grid. "
       "Not offered for a bank, whose borrowings are its raw material.")
S("ev-ebitda-peers", "research", "Valuer", "S", False,
  "A peer table built by hand", run=_ev_ebitda,
  note="The multiple is computed and basis-checked; the peer set needs prices.")
S("sum-of-parts", "research", "Valuer", "L", False,
  "Valuing a conglomerate as one business", blocker=B.NEEDS_TEMPLATE)


# ── forecast desk ──────────────────────────────────────────────────────────
def _fc_setup(f=None):
    from sanad.agents.forecasts import forecast_from_trend
    f = f or fx.forecast_desk()
    fc = forecast_from_trend(f["evidence"], "acme", "revenue", made_at=f["made_at"])
    return f, fc

def _fundamental_forecast(f=None):
    _, fc = _fc_setup(f)
    return {"target": fc.target_period, "value": fc.value, "basis": fc.basis}

def _freeze_forecast(f=None):
    import sqlite3
    f, fc = _fc_setup(f)
    frozen = f["log"].freeze(fc, f["evidence"])
    try:
        f["log"]._db.execute("UPDATE forecasts SET value = '0'")
    except sqlite3.DatabaseError:
        return {"frozen_id": frozen.id, "edit_refused": True}
    raise AssertionError("a frozen forecast was editable")

def _score_forecast(f=None):
    f, fc = _fc_setup(f)
    frozen = f["log"].freeze(fc, f["evidence"])
    f["evidence"].add(f["late_actual"], f["pages"])
    s = f["log"].score(frozen, f["evidence"])
    return {"miss": s.error.miss, "pct": s.error.pct, "actual_page": s.actual.page}

def _backtest(f=None):
    from dataclasses import replace
    f, fc = _fc_setup(f)
    f["log"].freeze(fc, f["evidence"])
    f["log"].freeze(replace(fc, value=fc.value - 30, made_at=f["revised_at"],
                            basis="revised"), f["evidence"])
    f["evidence"].add(f["late_actual"], f["pages"])
    r = f["log"].track_record("forecaster", f["evidence"], as_at=f["backtest_at"])
    return {"visible": r.scored, "mean_abs_pct": r.mean_abs_pct}

def _scenario_builder(f=None):
    from sanad.calc.forecast import scenarios
    _, fc = _fc_setup(f)
    r = scenarios(fc.value, D("0.05"))
    return {"low": r.low, "base": r.base, "high": r.high}

def _track_record(f=None):
    f, fc = _fc_setup(f)
    f["log"].freeze(fc, f["evidence"])
    f["evidence"].add(f["late_actual"], f["pages"])
    r = f["log"].track_record("forecaster", f["evidence"])
    return {"scored": r.scored, "pending": r.pending, "mean_abs_pct": r.mean_abs_pct}

# ═════════════════════════════════════════════════════ FORECAST DESK (6)
S("fundamental-forecast", "forecast", "Forecaster", "M", False,
  "A forecast tab nobody revisits", run=_fundamental_forecast,
  note="A naive trend from two cited years: the honest baseline later methods must beat.")
S("freeze-forecast", "forecast", "Forecaster", "M", True,
  "Quietly editing a forecast after the fact", run=_freeze_forecast,
  note="SQLite triggers refuse UPDATE and DELETE; a revision is a new row.")
S("score-forecast", "forecast", "Forecaster", "M", True,
  "Never checking whether you were right", run=_score_forecast,
  note="Scored only against a cited actual; unreported outcomes stay pending.")
S("point-in-time-backtest", "forecast", "Forecaster", "M", False,
  "A backtest that peeks at the future", run=_backtest)
S("scenario-builder", "forecast", "Forecaster", "S", False,
  "One number instead of a range", run=_scenario_builder)
S("track-record", "forecast", "Forecaster", "S", False,
  "No record of which agent forecasts well", run=_track_record)

# ═══════════════════════════════════════════ MARKET, FUNDS & SHARIA (10)
S("sharia-multi-method", "market", "Market, Funds & Sharia Checker", "M", True,
  "A single yes/no verdict", run=_sharia_multi)
S("lease-sensitivity", "market", "Market, Funds & Sharia Checker", "M", False,
  "Not knowing leases can flip the verdict", run=_lease_sensitivity)
S("threshold-early-warning", "market", "Market, Funds & Sharia Checker", "M", False,
  "Finding out only after a stock fails", run=_threshold_warning)
S("foreign-ownership-headroom", "market", "Market, Funds & Sharia Checker", "M", True,
  "Picking a stock you cannot actually buy", blocker=B.NEEDS_PRICES)
S("liquidity-days-to-exit", "market", "Market, Funds & Sharia Checker", "M", False,
  "Assuming any position can be sold", run=_days_to_exit,
  note="The maths runs; real volumes need licensed data.")
S("fund-look-through", "market", "Market, Funds & Sharia Checker", "S", True,
  "Not seeing what a fund actually holds", run=_look_through)
S("purification-calc", "market", "Market, Funds & Sharia Checker", "S", False,
  "A manual purification sum", run=_purification)
S("fee-drag", "market", "Market, Funds & Sharia Checker", "S", False,
  "Ignoring what fees cost over time", run=_fee_drag)
S("etf-tracking-difference", "market", "Market, Funds & Sharia Checker", "L", False,
  "Assuming an ETF matches its index", run=_tracking_diff,
  note="The comparison runs; real return series need licensed data.")
S("fund-dealing-terms", "market", "Market, Funds & Sharia Checker", "L", False,
  "Discovering the redemption notice too late", blocker=B.NEEDS_LLM)

# ══════════════════════════════════════════════════ QUALITY CONTROL (5)
S("recompute-metric", "quality", "Fact Checker", "M", False,
  "Trusting a single calculation", run=_recompute_metric,
  note="A derived figure is marked derived and never stored as a quoted fact.")
S("evidence-sufficiency", "quality", "Fact Checker", "M", False,
  "A claim with no source", run=_evidence_sufficiency)
S("unsupported-claim-detector", "quality", "Fact Checker", "M", True,
  "An AI answer that merely sounds right", run=_unsupported_claim_detector,
  note="Ignores page references, years and dates, so the flags mean something.")
S("publish-gate", "quality", "Fact Checker", "M", False,
  "Nothing — this is the stop button", run=_publish_gate,
  note="Blocks on an unsupported figure or an unresolved disagreement. It "
       "blocks; it does not warn.")
S("consistency-check", "quality", "Fact Checker", "S", False,
  "Two agents disagreeing silently", run=_consistency_check,
  note="Unit-aware: 11.1 AED bn and 11,100 AED mn are agreement, not conflict.")

# ═══════════════════════════════════════════════════ CLIENT LOUNGE (10)
S("rule-setup", "wealth", "Client Profile Specialist", "M", False,
  "Rules kept in the advisor's head", run=_rule_setup)
S("ips-monitor", "wealth", "Client Profile Specialist", "M", False,
  "A quarterly review that misses things", run=_ips_monitor)
S("hidden-concentration-check", "wealth", "Client Profile Specialist", "M", True,
  "Owning the same company twice without knowing", run=_hidden_concentration)
S("weekly-advisor-report", "wealth", "Report Writer", "M", False,
  "A report written by hand every week", blocker=B.NEEDS_LLM)
S("income-ladder-match", "wealth", "Client Profile Specialist", "S", True,
  "Hoping the cash is there when it is needed", run=_income_ladder)
S("ips-interview", "wealth", "Client Profile Specialist", "S", False,
  "A paper risk questionnaire", blocker=B.NEEDS_LLM)
S("contradiction-check", "wealth", "Client Profile Specialist", "S", False,
  "A client who wants high returns and no risk", blocker=B.NEEDS_LLM)
S("arabic-english-writer", "wealth", "Report Writer", "S", False,
  "Paying for translation", blocker=B.NEEDS_LLM)
S("explain-breach", "wealth", "Report Writer", "S", False,
  "Jargon the client cannot follow", blocker=B.NEEDS_LLM)
S("voice-summary", "wealth", "Report Writer", "S", False,
  "A report nobody reads", blocker=B.NEEDS_VOICE)

# ═══════════════════════════════════════════════════ COMMAND CENTRE (6)
S("plan-investigation", "command", "Coordinator — Saqr", "M", False,
  "Deciding by hand what to look at", run=_plan_investigation,
  note="Deterministic text matching, so planning costs no quota. It ranks "
       "pages and states its reasons; it does not claim to understand them.")
S("assign-task", "command", "Coordinator — Saqr", "M", False,
  "A research manager allocating work", blocker=B.NEEDS_STORE)
S("route-challenge", "command", "Coordinator — Saqr", "M", True,
  "Disagreements that never get resolved", run=_route_challenge,
  note="Audited statements outrank presentations; equal standing escalates "
       "to a human.")
S("stop-or-continue", "command", "Coordinator — Saqr", "M", False,
  "Research that runs forever", run=_stop_or_continue,
  note="Distinguishes a finished run from one that ran out of quota, because "
       "a report built on the second must say what it never found.")
S("daily-briefing", "command", "Coordinator — Saqr", "S", False,
  "Reading every filing yourself", run=_daily_briefing,
  note="Reports what is missing and what it would cost, not only what is "
       "known.")
S("voice-command", "command", "Coordinator — Saqr", "S", False,
  "Clicking through screens", blocker=B.NEEDS_VOICE)


# ═══════════════════════════════════════════════ TOKENIZATION DESK (10)
# The desk mints nothing, holds nothing and trades nothing. It checks what a
# tokenized asset claims against what the sponsor actually filed, which is the
# gap the market's own enforcement actions have been about.

def _token_fee_stack(f=None):
    f = f or fx.token_offering()
    o = f["offering"]
    return {"gross": o.gross_yield, "fees": dict(o.fees),
            "drag": tokenized.fee_drag(o), "net": tokenized.net_yield(o)}

def _token_backing_check(f=None):
    f = f or fx.token_offering()
    o = f["offering"]
    supported = tokenized.backing_supported(
        o.claimed_asset_value, f["filed_value"],
        f["filed_decimals"], f["filed_scale"])
    return {"token": o.token_id, "claimed": o.claimed_asset_value,
            "filed": f["filed_value"] * f["filed_scale"],
            "supported": supported,
            "verdict": "supported by the filing" if supported
                       else "not supported by the filing"}

def _token_suitability(f=None):
    f = f or fx.token_offering()
    c = fx.client()
    breaches = tokenized.suitability_breaches(
        f["offering"], c["profile"], f["weight"])
    return {"breaches": [{"kind": b.kind, "detail": b.detail,
                          "policy": b.policy, "verified": b.verified}
                         for b in breaches],
            "count": len(breaches)}

def _token_liquidity_claim(f=None):
    f = f or fx.token_offering()
    o = f["offering"]
    return {"advertised_days": o.advertised_days_to_exit,
            "observed_days": o.observed_days_to_exit,
            "used": o.days_to_exit, "verified": o.exit_is_verified,
            "overstated_by": (None if not o.exit_is_verified
                              else o.observed_days_to_exit
                                   - (o.advertised_days_to_exit or 0))}

S("token-disclosure-check", "tokenization", "Token Verifier", "M", True,
  "Nobody — the offering document is taken on trust", run=_token_backing_check,
  note="Containment, not equality: a filing printed to the nearest million "
       "states a band, and a claim outside that band is the finding.")
S("token-fee-stack", "tokenization", "Wrapper Analyst", "M", False,
  "A gross yield quoted as if it were net", run=_token_fee_stack,
  note="Adds up fees that sit in three places in the document. The gap "
       "between gross and net is often the whole investment case.")
S("token-suitability-check", "tokenization", "Token Verifier", "M", True,
  "A tokenized asset sold against an unread policy", run=_token_suitability,
  note="Reports breaches of the client's own signed policy and stops there. "
       "It does not recommend, because recommending is licensed activity.")
S("token-liquidity-claim", "tokenization", "Wrapper Analyst", "M", False,
  "An advertised exit nobody measured", run=_token_liquidity_claim,
  note="Observed days to exit override the brochure. Where nothing has been "
       "measured the output says so rather than repeating the claim.")
S("offering-terms-reader", "tokenization", "Token Verifier", "M", False,
  "Reading 80 pages of token terms", blocker=B.NEEDS_OFFERING)
S("sponsor-credit-view", "tokenization", "Token Verifier", "M", False,
  "Buying the building and ignoring the builder", blocker=B.NEEDS_OFFERING)
S("redemption-path-check", "tokenization", "Wrapper Analyst", "S", False,
  "Discovering at exit that there is no exit", blocker=B.NEEDS_OFFERING)
S("sharia-token-screen", "tokenization", "Token Verifier", "S", False,
  "Assuming the wrapper inherits the asset's ruling", blocker=B.NEEDS_OFFERING)
S("token-vs-nav-drift", "tokenization", "Wrapper Analyst", "S", False,
  "A token trading away from the asset behind it", blocker=B.NEEDS_PRICES)
S("platform-licence-check", "tokenization", "Token Verifier", "S", False,
  "Not knowing whether the platform is licensed", blocker=B.NOT_STARTED,
  note="Deliberately not automated: a licence register is a legal fact about "
       "a named firm and a wrong answer here is worse than no answer.")


# ══════════════════════════════════════════ bank capital (4) — see sanad/calc/bank.py
# A bank has no leverage ratio worth quoting: deposits are its product and there
# is no EBITDA. What constrains it is capital against risk-weighted assets,
# measured off a floor the central bank publishes. These four were the gap that
# made `analyse` on a bank refuse while the figures to answer it sat in the
# store, read and cited.

def _capital_stack(f, which=None):
    source = f if which is None else f[which]
    return (bank.CapitalStack(cet1=source["cet1"], at1=source["at1"],
                              tier2=source["tier2"]),
            bank.RiskWeightedAssets(credit=source["rwa_credit"],
                                    market=source["rwa_market"],
                                    operational=source["rwa_operational"]))

def _capital_rebuild(f=None):
    f = f or fx.bank_capital()
    stack, rwa = _capital_stack(f)
    return bank.capital_ratios(stack, rwa)

def _regulatory_headroom(f=None):
    f = f or fx.bank_capital()
    ratios = _capital_rebuild(f)
    floors = {k: D(v) for k, v in f["minimums"].items()}
    binds, points = bank.binding_constraint(ratios.as_map(), floors)
    return {
        "room": {name: bank.headroom(value, floors[name], ratios.rwa_total)
                 for name, value in ratios.as_map().items()},
        "binds": binds, "points": points,
    }

def _capital_attribution(f=None):
    f = f or fx.bank_capital()
    close_stack, close_rwa = _capital_stack(f)
    open_stack, open_rwa = _capital_stack(f, "opening")
    return bank.decompose_ratio_change(
        opening_capital=open_stack.total, opening_rwa=open_rwa.total,
        closing_capital=close_stack.total, closing_rwa=close_rwa.total)

def _route_question(f=None):
    from sanad.agents import router
    store = f or fx.routed_store()
    subject = "a-listed-bank"
    return {
        "available": [a.id for a in router.available(store, subject)],
        "tried": [{"id": o.analysis.id, "available": o.available,
                   "lacks": o.refusal[:90]} for o in router.offers(store, subject)],
    }

S("capital-adequacy-rebuild", "research", "Debt & Sukuk Detective", "M", True,
  "Taking a bank's published capital ratio on trust", run=_capital_rebuild,
  note="Rebuilds CET1, Tier 1 and total capital from the three layers and the "
       "three risk-weighted asset components, so the published ratio becomes a "
       "claim that can be checked rather than an input.")
S("regulatory-headroom", "research", "Debt & Sukuk Detective", "M", True,
  "Reading one ratio and assuming it is the binding one",
  run=_regulatory_headroom,
  note="Measures each ratio against the CBUAE floor and names which one binds. "
       "The floors are not parallel, so the comfortable ratio is not the one "
       "that constrains the next decision.")
S("capital-ratio-attribution", "research", "Debt & Sukuk Detective", "M", True,
  "Reporting that a ratio fell, without saying why",
  run=_capital_attribution,
  note="Splits a ratio's move into the capital effect and the balance-sheet "
       "effect. A ratio that fell because the bank grew is a different "
       "sentence from one that fell because capital was lost.")
S("route-question", "command", "Coordinator — Saqr", "M", True,
  "Asking every company the same hardcoded question", run=_route_question,
  note="Decides which analysis this subject's evidence supports by attempting "
       "each one, so no sector is ever asserted. A refusal names both the "
       "figures that are missing and the questions that would work.")


# ══════════════════════════════════ the client file (3) — see sanad/agents/clients.py
# The twelve IPS rules worked against a Profile that vanished when the process
# ended, so SANAD could judge suitability and could not evidence that it had.
# These three read the file that now survives: the policy's own history, the
# record of what was judged against which version, and the review clock.

def _ips_versions(f=None):
    store = f or fx.client_file()
    ref = store.clients()[0].ref
    history = store.ips_history(ref)
    return {
        "client": ref, "versions": len(history),
        "current": store.current_ips(ref).version,
        "changed": [{"version": v.version,
                     "signed_off_on": v.signed_off_on,
                     "max_stress_loss": v.profile.max_stress_loss}
                    for v in history],
    }

def _suitability_record(f=None):
    store = f or fx.client_file()
    ref = store.clients()[0].ref
    runs = store.suitability_history(ref)
    stale = {r.run_at for r in store.stale_records(ref)}
    return {
        "client": ref, "runs": len(runs),
        "records": [{"as_at": r.as_at, "ips_version": r.ips_version,
                     "breaches": r.breaches, "failed": list(r.failed_rules),
                     "judged_against_a_superseded_policy": r.run_at in stale}
                    for r in runs],
    }

def _review_clock(f=None):
    store = f or fx.client_file()
    ref = store.clients()[0].ref
    ips = store.current_ips(ref)
    return {
        "as_at": fx.AS_AT,
        "due": store.due_for_review(fx.AS_AT),
        "current_signed_off_on": ips.signed_off_on,
        "review_months": ips.profile.review_months,
    }

S("ips-version-history", "wealth", "Client Profile Specialist", "M", True,
  "An investment policy statement edited in place in a Word document",
  run=_ips_versions,
  note="A changed limit writes a new version and leaves the old one intact. "
       "A policy edited in place destroys the only evidence of what the "
       "advice was measured against.")
S("suitability-record", "wealth", "Client Profile Specialist", "M", True,
  "A suitability file nobody can reconstruct after the fact",
  run=_suitability_record,
  note="Each run names the policy version it was judged against, so a "
       "decision can be reproduced years later. Records append; none is ever "
       "amended, and a run judged against a superseded policy is flagged by "
       "reading rather than by rewriting it.")
S("review-due-list", "wealth", "Client Profile Specialist", "S", False,
  "Noticing a review is overdue when the client asks", run=_review_clock,
  note="The review interval is in the policy, so the clock is derived from "
       "the file rather than kept in somebody's calendar.")
