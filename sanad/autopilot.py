"""Autopilot: one goal in, a cited result or an honest refusal out.

The championship's test for an agent is five steps: receive a goal, decide the
steps, use tools or data, take an action, return a result. This module is the
front door that runs all five, for three goals a wealth manager actually has:

    company_question  "Can SANAD answer this question about this company?"
    client_review     "Is this client's portfolio inside the policy she signed?"
    token_check       "Should this client be offered this tokenised property?"

Each run is a list of steps. A step names the agent that took it, the tool it
used, *why* it was taken, what came back, and how long it took. Nothing in a
step is written for show: every line is produced by the call it describes.

What the autopilot will not do on its own, by design:

- spend model pages. A reading plan is proposed with its cost and waits for a
  person, because the page budget belongs to the person paying for it;
- send anything to a client. The last step of every run is a person's decision;
- report an untested limit as kept, or publish a figure nobody read.

The language model appears in exactly one place in SANAD, reading filings. The
autopilot plans that reading but does not perform it unless the operator runs
it with approval on the machine that holds the filings (`sanad fill --go`).
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Callable, Dict, List, Optional

from sanad.labels import figure, when

NAMES = {"aldar": "Aldar", "dib": "Dubai Islamic Bank", "enbd": "Emirates NBD",
         "cbd": "Commercial Bank of Dubai", "gfh": "GFH", "airarabia": "Air Arabia",
         "apple": "Apple", "microsoft": "Microsoft", "nvidia": "NVIDIA", "amazon": "Amazon", "alphabet": "Alphabet"}
RUN_LOG = Path("data/runs/autopilot.jsonl")
PLANS = Path("data/evidence/fill-plans.json")
FILINGS = Path("data/filings")

# Which agent owns each analysis, as the skill catalogue assigns it.
ANALYST = {
    "corporate-leverage": "Debt & Sukuk Detective",
    "bank-capital-rebuild": "Debt & Sukuk Detective",
    "bank-capital-headroom": "Debt & Sukuk Detective",
    "bank-capital-change": "Debt & Sukuk Detective",
    "bank-review": "Debt & Sukuk Detective",
    "market-multiples": "Valuer",
    "business-health": "Business Health Checker",
}


@dataclass
class Step:
    n: int
    agent: str
    action: str
    tool: str
    why: str
    result: str
    status: str = "done"          # done | refused | blocked | waiting | not-built
    detail: List[str] = field(default_factory=list)
    ms: int = 0


@dataclass
class Run:
    goal: str
    kind: str
    started: str
    steps: List[Step] = field(default_factory=list)
    outcome: str = ""             # answered | refused | breaches | clear | blocked
    result: str = ""
    approval: Optional[Dict] = None
    labels: List[str] = field(default_factory=list)

    def do(self, agent: str, action: str, tool: str, why: str,
           work: Callable[[], tuple]) -> object:
        """Run one step, timing the real call, and record what it returned."""
        t0 = time.perf_counter()
        value, result, status, detail = work()
        self.steps.append(Step(len(self.steps) + 1, agent, action, tool, why,
                               result, status, list(detail),
                               int((time.perf_counter() - t0) * 1000)))
        return value

    def to_dict(self) -> dict:
        return asdict(self)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log(run: Run, path: Path = RUN_LOG) -> None:
    """Append the run to the execution log. One JSON object per line."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(run.to_dict(), ensure_ascii=False, default=str) + "\n")
    except OSError:
        pass        # a read-only host still runs the goal; it just cannot keep the log


def _pct(x) -> str:
    s = f"{Decimal(x) * 100:.2f}".rstrip("0").rstrip(".")
    return f"{s}%"


def record_plans(store) -> int:
    """Run every refused analysis's gap plan on this machine and keep the result.

    The public demo has no filings, so it shows these recorded plans, labelled.
    """
    from sanad.agents.router import offers

    n = 0
    for subject in sorted({f.subject for f in store.all() if f.subject}):
        for o in offers(store, subject):
            if not o.available:
                _fill_plan(store, subject, o.analysis.id, o.refusal, budget_left=55)
                n += 1
    return n


# ───────────────────────────────────────────────────── goal 1: a company question

def _fill_plan(store, subject: str, analysis_id: str, refusal: str, budget_left: int):
    """Plan the pages that would fill the gap, live when the filings are on disk.

    On a machine without the filings (a public demo server, by design: they are
    the issuers' copyright) the plan recorded on the operator's machine is used,
    and the step says so.
    """
    from sanad.agents.gaps import missing_from, plan_fill

    missing = missing_from(refusal)
    folder = FILINGS / subject
    if folder.is_dir() and any(folder.glob("*.pdf")):
        from sanad.agents.pdfpages import read_pages
        docs = {p.name: read_pages(str(p)) for p in sorted(folder.glob("*.pdf"))
                if not (p.name.endswith("_arabic.pdf")
                        and p.with_name(p.name.replace("_arabic", "_english")).exists())}
        already = {(f.doc, f.page) for f in store.all() if f.subject == subject}
        plan = plan_fill(missing, docs, budget_left=budget_left, already_read=already)
        out = {"source": "live", "docs": sorted(docs), "missing": missing,
               "picks": [asdict(p) for p in plan.picks],
               "leads": [asdict(p) for p in plan.leads],
               "uncovered": plan.uncovered, "note": plan.note, "cost": plan.cost}
        _save_plan(subject, analysis_id, out)
        return out
    recorded = _load_plans().get(f"{subject}/{analysis_id}")
    if recorded:
        return {**recorded, "source": "recorded"}
    return {"source": "none", "missing": missing, "picks": [], "leads": [],
            "uncovered": [k for k, _ in missing], "cost": 0,
            "note": "no filings on this machine and no recorded plan"}


def _load_plans() -> dict:
    try:
        return json.loads(PLANS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_plan(subject: str, analysis_id: str, plan: dict) -> None:
    plans = _load_plans()
    plans[f"{subject}/{analysis_id}"] = {**plan, "recorded_on": _now()[:10]}
    try:
        PLANS.write_text(json.dumps(plans, indent=1, default=list), encoding="utf-8")
    except OSError:
        pass


def _budget():
    from sanad.agents.budget import DEFAULT_LEDGER, Budget
    if Path(DEFAULT_LEDGER).exists():
        return Budget(limit=100, path=DEFAULT_LEDGER)
    return None


def company_question(store, subject: str, analysis_id: Optional[str] = None,
                     record: bool = True) -> Run:
    """Answer one question about one company from cited evidence, or refuse."""
    from sanad.agents import weakest
    from sanad.agents.coordinator import evidence_sufficiency, publish_gate
    from sanad.agents.router import ANALYSES, offers

    name = NAMES.get(subject, subject.upper())
    asked = next((a for a in ANALYSES if a.id == analysis_id), None)
    goal = f"{name}: {asked.question if asked else 'what can the evidence answer?'}"
    run = Run(goal=goal, kind="company_question", started=_now())

    facts = [f for f in store.all() if f.subject == subject]
    run.do("Coordinator — Saqr", "Check what has been read about the company",
           "evidence store", "Nothing about a company is assumed; the run starts from what was read.",
           lambda: (None,
                    f"{len(facts)} cited facts about {name}, from "
                    f"{len({f.doc for f in facts})} filings" if facts
                    else f"Nothing has been read about {name}.",
                    "done" if facts else "refused", []))
    if not facts:
        run.outcome, run.result = "refused", f"There is no evidence about {name}. Read a filing first."
        return _finish(run, record)

    tried = run.do(
        "Coordinator — Saqr", "Try every analysis against the evidence", "route-question",
        "Which questions this company's filings can answer is found out by trying, never assumed from its sector.",
        lambda: (lambda t: (t, f"{sum(o.available for o in t)} of {len(t)} analyses can be answered",
                            "done", [f"{'✓' if o.available else '✕'} {o.analysis.question}" for o in t]))(
            offers(store, subject)))

    ready = [o for o in tried if o.available]
    chosen = (next((o for o in tried if o.analysis.id == analysis_id), None)
              if analysis_id else (ready[0] if ready else None))
    if chosen is None:
        run.outcome, run.result = "refused", "No analysis can be answered from what has been read."
        return _finish(run, record)
    run.do("Coordinator — Saqr", "Decide how to proceed", "plan",
           "An answerable question goes to the analyst; an unanswerable one goes to the gap planner, never to a guess.",
           lambda: (None, ("Answerable: send to the " + ANALYST[chosen.analysis.id]) if chosen.available
                    else "Not answerable from what was read: plan what would answer it",
                    "done", [chosen.analysis.question]))

    if chosen.available:
        return _answer(run, store, subject, chosen, record)
    return _refuse(run, store, subject, chosen, record)


def _answer(run, store, subject, chosen, record):
    from sanad.agents import weakest
    from sanad.agents.coordinator import publish_gate
    from sanad.office import _amount, _value

    view = chosen.view
    run.do("Filings Reader", "Hand over the cited figures", "cite-page",
           "Every figure the analyst uses must carry its document, page and quote.",
           lambda: (None, f"{len(view.inputs)} figures, each quoted from its page", "done",
                    [f"{figure(c.key)}: {_amount(c.value, c.unit)} · {when(c.period)} · "
                     f"{c.doc} p.{c.page} · “{' '.join(c.quote.split())[:70]}”" for c in view.inputs]))
    big = _value(view)
    run.do(ANALYST[chosen.analysis.id], "Calculate the answer", chosen.analysis.id,
           "Arithmetic is done in exact decimal code, never by the language model.",
           lambda: (None, f"{big['big']} {big['what']}", "done", [view.sentence()]))
    link = weakest.find(view)
    run.do("Fact Checker", "Find the weakest point", "weakest-link",
           "An answer is challenged at its weakest point before anyone relies on it.",
           lambda: (None, link.first.title if link.first else "No weak point found", "done",
                    [f"{w.title}: {w.detail}" for w in link.weaknesses] +
                    ([link.break_text] if link.break_text else [])))
    gate = publish_gate(view.sentence(), store, subject=subject,
                        derived=getattr(view, "derived_values", ()),
                        inputs=getattr(view, "inputs", None))
    run.do("Chief Risk & Compliance Officer", "Decide whether it may be published", "publish-gate",
           "A claim may leave only if every figure in it was read or derived from figures that were.",
           lambda: (None, "Allowed" if gate.allowed else "Blocked",
                    "done" if gate.allowed else "blocked", gate.reasons))
    if gate.allowed:
        run.outcome, run.result = "answered", view.sentence()
        run.approval = {"ask": "Approve this answer for use with clients, or send it back.",
                        "options": ["Approve", "Send back"]}
    else:
        run.outcome, run.result = "blocked", "Withheld by the publish gate: " + "; ".join(gate.reasons)
    return _finish(run, record)


def _refuse(run, store, subject, chosen, record):
    from sanad.agents.gaps import missing_from

    missing = missing_from(chosen.refusal)
    run.do("Fact Checker", "Name exactly what is missing", "evidence-sufficiency",
           "A refusal must say what would make the question answerable.",
           lambda: (None, f"{len(missing)} figures were never read", "refused",
                    [f"{figure(k)} ({when(p)})" for k, p in missing]))
    budget = _budget()
    left = budget.remaining() if budget else 0
    plan = run.do("Coordinator — Saqr", "Plan the reading that would fill the gap", "plan-investigation",
                  "Pages are chosen by searching the filings without a model call, so planning costs nothing.",
                  lambda: (lambda p: (p, _plan_said(p), "done", _plan_lines(p)))(
                      _fill_plan(store, subject, chosen.analysis.id, chosen.refusal, left)))
    spend = plan["cost"]
    run.do("Chief Investment Officer", "Decide whether the reading is worth paying for", "stop-or-continue",
           "Pages are only worth reading if they can complete the answer.",
           lambda: (None,
                    (f"Worth {spend} page(s) of the {left} left. Waiting for a person to approve the spend."
                     if spend else "Nothing worth paying for: no page on disk completes the answer. 0 pages spent."),
                    "waiting" if spend else "done",
                    [f"Page budget: {budget.summary()}" if budget else "Page budget: no ledger on this machine"]))
    run.outcome = "refused"
    run.result = (f"Not answered: {', '.join(figure(k) for k, _ in missing)} "
                  f"{'is' if len(missing) == 1 else 'are'} in nothing read. Nothing was guessed or borrowed.")
    if spend:
        run.approval = {"ask": f"Approve reading {spend} page(s) to try to answer this?",
                        "options": ["Approve the reading", "Leave it unanswered"], "plan": plan}
    else:
        run.approval = {"ask": "Find a filing that holds these figures, or leave the question unanswered.",
                        "options": ["Leave it unanswered"]}
    return _finish(run, record)


def _plan_said(p: dict) -> str:
    src = {"live": "searched the filings on this machine",
           "recorded": f"recorded on the operator's machine ({p.get('recorded_on', '')}); "
                       "the filings are not on this server",
           "none": "no filings here"}[p["source"]]
    if p["picks"]:
        return f"Read {len(p['picks'])} page(s): {src}"
    return f"No page would complete the answer: {src}"


def _plan_lines(p: dict) -> List[str]:
    out = [f"read {x['doc']} page {x['page']} → {', '.join(figure(k) for k in x['keys'])}" for x in p["picks"]]
    out += [f"lead only: {x['doc']} page {x['page']} mentions {', '.join(figure(k) for k in x['keys'])}"
            for x in p["leads"]]
    if p["uncovered"]:
        out.append("on no page on disk: " + ", ".join(figure(k) for k in p["uncovered"]))
    if p.get("note"):
        out.append(p["note"])
    return out


# ─────────────────────────────────────────────────────── goal 2: a client review

def client_file(holdings: Optional[Dict[str, float]] = None, limits: Optional[Dict] = None) -> dict:
    """The invented client, with any holdings or limits a person has changed."""
    from sanad.skills import fixtures as fx

    f = fx.client()
    if holdings:
        f["portfolio"] = replace(f["portfolio"], holdings=[
            replace(h, value=Decimal(str(holdings.get(h.instrument, h.value))))
            for h in f["portfolio"].holdings],
            cash=Decimal(str(holdings.get("Cash", f["portfolio"].cash))))
    if limits:
        f["profile"] = replace(f["profile"], **{k: Decimal(str(v)) if isinstance(v, (int, float)) and k != "max_days_to_exit" else v
                                                 for k, v in limits.items()})
    return f


def client_review(f: Optional[dict] = None, record: bool = True) -> Run:
    """Test every limit in the client's signed policy, looking inside her funds."""
    from sanad.calc.portfolio import look_through
    from sanad.calc.rules import Status, run_rules
    from sanad.skills import fixtures as fx

    f = f or client_file()
    p = f["profile"]
    run = Run(goal=f"Client {p.client_ref} (fictional): is the portfolio inside the policy she signed?",
              kind="client_review", started=_now(),
              labels=["Invented client: no real person's data is held."])
    pf = f["portfolio"]
    run.do("Client Profile Specialist", "Open the client file", "ips-version-history",
           "A portfolio is judged against the policy in force, never one edited later.",
           lambda: (None, f"Policy signed {p.signed_off_on:%d %b %Y}; portfolio AED {pf.total_value:,.0f}", "done",
                    [f"{h.instrument}: AED {h.value:,.0f}" for h in pf.holdings] + [f"Cash: AED {pf.cash:,.0f}"]))
    seen = run.do("Market, Funds & Sharia Checker", "Look inside the funds", "fund-look-through",
                  "A fund can hide a second holding in a company the client already owns.",
                  lambda: (lambda s: (s, f"Largest true exposure: {s.ranked()[0].issuer} "
                                         f"{_pct(s.share_of(s.ranked()[0].issuer))}", "done",
                                      [f"{e.issuer}: {_pct(e.direct / s.total_value)} held + "
                                       f"{_pct(e.via_funds / s.total_value)} inside funds = "
                                       f"{_pct(e.total / s.total_value)}" for e in s.ranked()]))(
                      look_through(pf, f["funds"], f["as_at"])))
    ev = fx.evidence_for(f)
    results = run.do("Client Profile Specialist", "Test all 12 limits", "ips-monitor",
                     "Each limit is retested from the calculators; a limit with no data is unknown, never kept.",
                     lambda: (lambda r: (r, _rule_count(r), "done",
                                         [f"{x.code} {x.name}: {x.status.value} · {x.detail}" for x in r]))(
                         run_rules(p, ev)))
    broken = [r for r in results if r.status is Status.RED]
    unknown = [r for r in results if r.status is Status.UNKNOWN]
    run.do("Chief Risk & Compliance Officer", "Decide what may go to the client", "publish-gate",
           "Breaches go out traced to the limit she signed; untested limits go out as unknown.",
           lambda: (None, f"{len(broken)} breaches cleared to send; {len(unknown)} limits marked unknown",
                    "done", [f"✕ {r.code} {r.name}: {r.detail}" for r in broken] +
                    [f"? {r.code} {r.name}: not tested, not passed" for r in unknown]))
    run.do("Report Writer", "Write the report in Arabic and English", "arabic-english-writer",
           "Needs a language model that is not connected, so this step does not run.",
           lambda: (None, "Not built yet: the facts above are what it would use", "not-built", []))
    run.outcome = "breaches" if broken else "clear"
    run.result = (f"{len(broken)} limits broken, {len(unknown)} cannot be tested yet."
                  if broken else f"No limit broken; {len(unknown)} cannot be tested yet.")
    run.approval = {"ask": "SANAD lists breaches; it does not recommend trades. The adviser decides what to do.",
                    "options": ["Send the breach list to the adviser", "Hold"]}
    return _finish(run, record)


def _rule_count(results) -> str:
    from collections import Counter
    c = Counter(r.status.value for r in results)
    return (f"{c.get('green', 0)} kept · {c.get('red', 0)} broken · "
            f"{c.get('amber', 0) + c.get('info', 0)} to watch · {c.get('unknown', 0)} unknown")


# ─────────────────────────────────────────────────────── goal 3: a token offer

def token_offer(**changes) -> dict:
    """The fictional tokenised tower, with any terms a person has changed."""
    from sanad.skills import fixtures as fx

    t = fx.token_offering()
    fees = changes.pop("fees", None)
    weight = changes.pop("weight", None)
    filed = changes.pop("filed_value_mn", None)
    o = replace(t["offering"], **{k: (Decimal(str(v)) if isinstance(v, float) else v)
                                  for k, v in changes.items()})
    if fees:
        o = replace(o, fees={k: Decimal(str(v)) for k, v in fees.items()})
    t["offering"] = o
    if weight is not None:
        t["weight"] = Decimal(str(weight))
    if filed is not None:
        t["filed_value"] = Decimal(str(filed))
    return t


def token_check(t: Optional[dict] = None, f: Optional[dict] = None, record: bool = True) -> Run:
    """Check a token's claims, fees and exit, then test it against the client's policy."""
    from sanad.calc import tokenized
    from sanad.calc.portfolio import look_through

    t, f = t or token_offer(), f or client_file()
    o, p = t["offering"], f["profile"]
    run = Run(goal=f"Client {p.client_ref} (fictional) is offered {o.token_id}: should it go to her?",
              kind="token_check", started=_now(),
              labels=["Test case: the token and the client are fictional."])
    filed = t["filed_value"] * t["filed_scale"]
    ok = tokenized.backing_supported(o.claimed_asset_value, t["filed_value"],
                                     t["filed_decimals"], t["filed_scale"])
    run.do("Token Verifier", "Check the claimed value against what was filed", "token-disclosure-check",
           "A token's brochure is a claim; the developer's audited accounts are evidence.",
           lambda: (None, "Supported by the filing" if ok else "Not supported by the filing",
                    "done" if ok else "refused",
                    [f"Claimed: AED {o.claimed_asset_value:,.0f}", f"Filed: AED {filed:,.0f}"]))
    net, drag = tokenized.net_yield(o), tokenized.fee_drag(o)
    run.do("Wrapper Analyst", "Take off the fees and measure the exit", "token-fee-stack",
           "The client keeps the net return, and can only leave as fast as buyers really appear.",
           lambda: (None, f"Keeps {_pct(net)} of a {_pct(o.gross_yield)} headline; exit {o.days_to_exit} days",
                    "done", [f"{k} fee: {_pct(v)}" for k, v in o.fees.items()] +
                    [f"Advertised exit: {o.advertised_days_to_exit} day(s); measured: {o.observed_days_to_exit} days"]))
    breaches = tokenized.suitability_breaches(o, p, t["weight"])
    seen = look_through(f["portfolio"], f["funds"], f["as_at"])
    held = seen.share_of(o.sponsor)
    run.do("Token Verifier", "Test it against her signed policy", "token-suitability-check",
           "A token on one building is a bet on one developer, so the developer counts against her limit.",
           lambda: (None, f"{len(breaches)} breaches of her policy", "done" if not breaches else "refused",
                    [f"{b.policy}: {b.detail}" for b in breaches] +
                    ([f"She already holds {o.sponsor} at {_pct(held)}, counting her funds"] if held else [])))
    run.do("Token Verifier", "Screen the token for Sharia", "sharia-token-screen",
           "Needs the token's offering document, which this test case does not have.",
           lambda: (None, "Not built yet: no offering document", "not-built", []))
    run.do("Chief Risk & Compliance Officer", "Decide what may go to the client", "publish-gate",
           "SANAD lists breaches; recommending is licensed advice and stays with the adviser.",
           lambda: (None, "The breach list may be sent; no recommendation is made", "done", []))
    run.outcome = "breaches" if breaches else "clear"
    run.result = (f"{len(breaches)} breaches of the client's policy." if breaches
                  else "No breach of the client's policy found.")
    run.approval = {"ask": "The client and her adviser decide.",
                    "options": ["Send the findings to the adviser", "Hold"]}
    return _finish(run, record)


def _finish(run: Run, record: bool) -> Run:
    if record:
        log(run)
    return run


GOALS = {"company_question": company_question, "client_review": client_review,
         "token_check": token_check}
