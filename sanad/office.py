"""What the office screen shows, taken from the evidence store.

`office/SANAD-HQ.html` opens by double-click with no server, so it cannot query
anything. This module writes SANAD's real results into the page between two
markers. The page used to act out invented findings about a real listed
company; everything it says about a company now comes through here.

Nothing here calls a model.
"""

from __future__ import annotations


import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import quote as urlquote

from sanad import markets
from sanad.agents import weakest
from sanad.agents.brief import build_brief
from sanad.agents.router import offers
from sanad.calc.money import D, round_to
from sanad.labels import day, figure, plain, when

START = "/* SANAD-DATA:START written by `sanad office`, do not edit */"
END = "/* SANAD-DATA:END */"
PAGE = Path("office/SANAD-HQ.html")

# Display names only. Which questions a company supports is still found by
# trying them; a company missing here is shown by its short code.
NAMES = {"aldar": "Aldar", "dib": "Dubai Islamic Bank", "enbd": "Emirates NBD"}

UNITS = {"AED_MN": "AED mn", "AED_BN": "AED bn", "AED_000": "AED '000",
         "PERCENT": "%", "TIMES": "x"}

STATUS = {"green": "Kept", "red": "Broken", "amber": "Watch",
          "info": "Note", "unknown": "Unknown"}


def _amount(value, unit: str) -> str:
    text = f"{value:,}"
    label = UNITS.get(unit, unit)
    return f"{text}{label}" if label in ("%", "x") else f"{text} {label}"


def _value(view) -> Dict[str, str]:
    """The one number a reader should see first, and what it measures."""
    if hasattr(view, "multiples"):
        lead = view.calculated[0]
        return {"big": lead.said, "what": lead.name.lower()}
    if hasattr(view, "flags"):
        lead = next((m for m in view.capital if m.value is not None), None) or view.known[0]
        return {"big": lead.said, "what": f"{lead.name}, {when(lead.period)}"}
    if hasattr(view, "calculated"):
        return {"big": f"{len(view.calculated)} of {len(view.rows)}",
                "what": f"health ratios calculated, {view.year}"}
    if hasattr(view, "headline"):
        return {"big": f"{view.headline.value}x", "what": "net debt to EBITDA"}
    if hasattr(view, "binding_room"):
        side = "above" if view.binding_room >= 0 else "below"
        return {"big": f"{abs(view.binding_room)} points", "what": f"{side} the regulator's minimum"}
    if hasattr(view, "change"):
        return {"big": f"{view.change.opening_ratio}% → {view.change.closing_ratio}%",
                "what": "total capital ratio"}
    return {"big": f"{view.ratios.car}%", "what": "total capital ratio, rebuilt"}


HYBRID_SAID = {"as_debt": "Notes counted as debt", "equity_credit_50": "Half counted as debt",
               "excluded": "Notes left out"}


def _part(name: str, value, say: str) -> dict:
    """One bar, or one piece of one. `say` is what a reader sees; `value` only sets the length."""
    return {"name": name, "value": float(value), "say": say}


def _row(label: str, *parts: dict, total: str = "", mark: Optional[dict] = None) -> dict:
    return {"label": label, "parts": list(parts), "total": total or parts[0]["say"], "mark": mark}


def _share(part, whole) -> Decimal:
    return round_to(D(part) / D(whole) * 100, 1)


def _charts(view) -> List[dict]:
    """The same answer as pictures. Every length comes from the calculation or a cited figure."""
    if hasattr(view, "multiples"):
        rows = [_row(m.name, _part(m.name, m.value, m.said)) for m in view.calculated if m.unit == "x"]
        return [{"kind": "bars", "title": "What the market pays", "note": "Times, from cited figures.",
                 "rows": rows}] if rows else []
    if hasattr(view, "flags"):
        rows = []
        for m in view.capital + view.liquidity:
            if m.value is None or m.unit != "%":
                continue
            mark = {"value": float(m.floor), "say": f"{m.floor}%"} if m.floor is not None else None
            rows.append(_row(m.name, _part(m.name, m.value, m.said), mark=mark))
        return [{"kind": "bars", "title": "Capital and liquidity",
                 "note": "Each bar is the bank's ratio. A line is its floor, where one was read or set by regulation.",
                 "markName": "Floor", "rows": rows}] if rows else []
    if hasattr(view, "calculated"):
        out = []
        for unit, title, note in (("%", "Growth, margins and returns", "Per cent, from cited figures."),
                                  ("x", "Liquidity and gearing", "Times, from cited figures.")):
            rows = [_row(cap(r.name), _part(r.name, r.value, r.said))
                    for r in view.calculated if r.unit == unit]
            if rows:
                out.append({"kind": "bars", "title": title, "note": note, "rows": rows})
        return out
    if hasattr(view, "headline"):
        # Bars in billions of whichever currency most inputs are in; a mixed-in other currency is left out.
        bn = {"_000": Decimal(1_000_000), "_MN": Decimal(1000), "_BN": Decimal(1)}
        scale = lambda u: next((bn[s] for s in bn if u.endswith(s)), None)
        ccys = [c.unit.split("_")[0] for c in view.inputs if scale(c.unit)]
        ccy = max(set(ccys), key=ccys.count) if ccys else "AED"
        sized = [(c, round_to(D(c.value) / scale(c.unit), 1)) for c in view.inputs
                 if scale(c.unit) and c.unit.startswith(ccy + "_")]
        charts = [
            {"kind": "bars", "title": "One choice moves the answer",
             "note": "Net debt to EBITDA, by how the hybrid notes are treated.",
             "rows": [_row(HYBRID_SAID[k], _part("Net debt to EBITDA", f.value, f"{f.value}x"))
                      for k, f in view.findings.items() if f.value is not None]},
            {"kind": "bars", "title": "What goes into it", "note": f"{ccy} billion, as cited below.",
             "rows": [_row(cap(figure(c.key)), _part(when(c.period), v, f"{v}")) for c, v in sized]},
        ]
        return [ch for ch in charts if ch["rows"]]
    if hasattr(view, "binding_room"):
        names = {"cet1": "CET1", "tier1": "Tier 1", "car": "Total capital"}
        return [{"kind": "bars", "title": "Room above the regulator's minimum",
                 "note": "Each bar is the bank's ratio. The line is the lowest it is allowed to be.",
                 "markName": "CBUAE minimum",
                 "rows": [_row(names[k], _part("Ratio", h.ratio, f"{h.ratio}%"),
                               mark={"value": float(h.minimum), "say": f"{h.minimum}%"})
                          for k in names if k in view.room for h in [view.room[k]]]}]
    if hasattr(view, "change"):
        c = view.change
        def step(label, value, start):
            return {"label": label, "from": float(start), "value": float(value), "say": f"{value:+}"}
        return [{"kind": "steps", "title": "What moved the ratio",
                 "note": "Total capital ratio, in percentage points.",
                 "rows": [
                     {"label": when(view.opening_period), "from": 0.0, "value": float(c.opening_ratio),
                      "say": f"{c.opening_ratio}%", "whole": True},
                     step("Capital", c.capital_effect, c.opening_ratio),
                     step("Risk-weighted assets", c.rwa_effect, c.opening_ratio + c.capital_effect),
                     {"label": when(view.closing_period), "from": 0.0, "value": float(c.closing_ratio),
                      "say": f"{c.closing_ratio}%", "whole": True}]}]
    s, r = view.stack, view.rwa
    def split(title, note, whole, parts):
        return {"kind": "parts", "title": title, "note": note,
                "parts": [_part(n, _share(v, whole), f"{_share(v, whole)}%") for n, v in parts]}
    return [split("What the capital is made of", "Share of total capital.", s.total,
                  [("CET1", s.cet1), ("Additional Tier 1", s.at1), ("Tier 2", s.tier2)]),
            split("Where the risk sits", "Share of risk-weighted assets.", r.total,
                  [("Credit", r.credit), ("Operational", r.operational), ("Market", r.market)])]


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _refusal(text: str, subject: str) -> str:
    """What is missing, naming the company the way the rest of the page does."""
    said = plain(text.split(". Read pages")[0]).rstrip(".") + "."
    return said.replace(f"for {subject}:", f"for {NAMES.get(subject, subject.upper())}:")


def _company(store, subject: str, as_at: str, forecasts, ledger, bilingual,
             filings: Path) -> dict:
    brief = build_brief(store, subject, as_at=as_at, forecasts=forecasts,
                        ledger=ledger, bilingual=bilingual)
    gates = {a.analysis: a for a in brief.answers}
    answers: List[dict] = []
    for o in offers(store, subject):
        if not o.available:
            continue
        link, told = weakest.find(o.view), gates[o.analysis.id]
        answers.append({
            "id": o.analysis.id, "question": o.analysis.question,
            "value": _value(o.view), "charts": _charts(o.view), "sentence": told.sentence,
            "gate": told.gate, "gateReasons": told.gate_reasons,
            "weak": [{"title": w.title, "detail": w.detail} for w in link.weaknesses],
            "break": link.break_text, "hasLimit": link.has_limit,
            "inputs": [{
                "label": figure(c.key), "value": _amount(c.value, c.unit),
                "when": when(c.period), "doc": c.doc, "page": c.page,
                "quote": " ".join(c.quote.split()),
                "href": f"../{filings.as_posix()}/{subject}/{urlquote(c.doc)}#page={c.page}",
            } for c in o.view.inputs],
        })
    return {
        "id": subject, "name": NAMES.get(subject, subject.upper()),
        "group": markets.group(subject), "listing": markets.listing(subject),
        "latest": when(brief.latest_balance_sheet) if brief.latest_balance_sheet else "",
        "answers": answers,
        "refusals": [{"id": r.analysis, "question": r.question,
                      "text": _refusal(r.text, subject),
                      "neverRead": r.never_read} for r in brief.refusals],
        "forecasts": [{
            "label": figure(f.key), "when": when(f.target_period),
            "value": _amount(round(f.value, 2), f.unit), "made": day(f.made_at),
            "result": ("Waiting for results" if f.status == "pending"
                       else f"Actual {f.actual:,}, {f.pct}% too {f.too}"),
        } for f in brief.forecasts],
        "documents": [{"doc": d.doc, "facts": d.facts, "pages": d.pages}
                      for d in brief.documents],
        "disagreements": len(brief.disagreements),
        "bilingual": ({"pages": bilingual_part.pages, "serious": bilingual_part.serious,
                       "headlines": bilingual_part.headlines}
                      if (bilingual_part := brief.bilingual) else None),
        "pagesSpent": brief.pages_spent,
    }


def _client_charts(f: dict, profile, rules: dict) -> List[dict]:
    """What the invented client holds, and how near each measured limit it sits."""
    from sanad.calc.portfolio import look_through

    pf = f["portfolio"]
    seen = look_through(pf, f["funds"], f["as_at"])
    total = seen.total_value
    pct = lambda v: f"{_share(v, total)}%"
    kinds = {"share": "Shares", "sukuk": "Sukuk", "etf": "Funds"}
    held = {}
    for h in pf.holdings:
        held[kinds[h.kind]] = held.get(kinds[h.kind], Decimal(0)) + h.value
    held["Cash"] = pf.cash
    top = profile.single_issuer_limit * 100
    refi, cash = rules["R5"].figures, rules["R2"].figures
    as_pct = lambda v: round_to(v * 100, 1)
    return [
        {"kind": "parts", "title": "What the client holds", "note": "Share of the whole portfolio.",
         "parts": [_part(n, _share(v, total), pct(v)) for n, v in held.items()]},
        {"kind": "bars", "title": "Exposure to each company, looking inside the fund",
         "note": "Share of the portfolio held directly, and through the fund.",
         "markName": f"Limit {top:.0f}%",
         "rows": [_row(e.issuer, _part("Held directly", _share(e.direct, total), pct(e.direct)),
                       _part("Through a fund", _share(e.via_funds, total), pct(e.via_funds)),
                       total=pct(e.total), mark={"value": float(top), "say": f"{top:.0f}%"})
                  for e in seen.ranked()]},
        {"kind": "bars", "title": "Debt that must be refinanced within 24 months",
         "note": "Share of the portfolio.", "markName": f"Limit {as_pct(refi['limit'])}%",
         "rows": [_row("Refinancing", _part("Exposure", as_pct(refi["exposure"]), f"{as_pct(refi['exposure'])}%"),
                       mark={"value": float(as_pct(refi["limit"])), "say": f"{as_pct(refi['limit'])}%"})]},
        {"kind": "bars", "title": "Money ready against money needed",
         "note": "Cash and holdings that can be sold within 30 days, against planned spending and the reserve.",
         "rows": [_row("Ready", _part("Amount", cash["liquid"], f"{cash['liquid']:,.0f}")),
                  _row("Needed", _part("Amount", cash["needed"], f"{cash['needed']:,.0f}"))]},
    ]


def _client() -> dict:
    """The invented persona, judged against the policy in force on the test date."""
    from sanad.calc.rules import run_rules
    from sanad.skills import fixtures as fx

    f, file = fx.client(), fx.client_file()
    ref = f["profile"].client_ref
    # The policy in force on the test date. The newest one was signed later, and
    # judging an earlier test against it would rewrite what was agreed.
    ips = [v for v in file.ips_history(ref) if v.signed_off_on <= f["as_at"]][-1]
    results = run_rules(ips.profile, fx.evidence_for(f))
    return {
        "charts": _client_charts(f, ips.profile, {r.code: r for r in results}),
        "ref": ref, "fictional": True, "asAt": day(f["as_at"].isoformat()),
        "version": ips.version, "signed": day(ips.signed_off_on.isoformat()),
        "rules": [{"code": r.code, "name": r.name,
                   "status": STATUS[r.status.value], "detail": r.detail}
                  for r in results],
    }


# Skills shown in "How it works". Most have run only on their own test case, and
# the page says so; one that ran on the real evidence store is marked as such.
CASES = ("token-disclosure-check", "token-liquidity-claim", "token-fee-stack",
         "token-suitability-check", "bank-valuation", "sharia-multi-method",
         "ratio-pack")


def _plain(o):
    import dataclasses
    if isinstance(o, Decimal): return float(o)
    if dataclasses.is_dataclass(o): return dataclasses.asdict(o)
    return str(o)


def _cases() -> dict:
    from sanad.skills.runner import run_skill
    out = {}
    for name in CASES:
        r = run_skill(name)
        value = json.loads(json.dumps(r.value, default=_plain)) if r.ok else None
        # A skill that ran on the live evidence store says so in its output.
        live = isinstance(value, dict) and "from live runs" in str(value.get("evidence", ""))
        out[name] = {"ok": bool(r.ok and not r.blocked), "testInputs": not live,
                     "value": value}
    return out


# Where the live app runs; each company in the office links to its page there.
from sanad.config import APP_URL  # noqa: E402  (one place for every setting)


def build(store, as_at: Optional[str] = None, forecasts=None, ledger=None,
          bilingual: Optional[dict] = None, limit: int = 100,
          filings: Path = Path("data/filings")) -> dict:
    subjects = markets.ordered({f.subject for f in store.all() if f.subject},
                               lambda s: NAMES.get(s, s.upper()))
    as_at = as_at or date.today().isoformat()
    return {
        "built": day(as_at), "facts": store.count(), "app": APP_URL,
        "pages": {"spent": sum(c.pages for c in ledger or ()), "limit": limit},
        "companies": [_company(store, s, as_at, forecasts, ledger,
                               (bilingual or {}).get(s), filings) for s in subjects],
        "client": _client(),
        "cases": _cases(),
    }


def stamp(html: str, payload: dict) -> str:
    """The page with its data block replaced. Everything else is untouched."""
    if html.count(START) != 1 or html.count(END) != 1:
        raise ValueError("the page must carry its data markers exactly once")
    before, rest = html.split(START)
    after = rest.split(END)[1]
    # "</" inside a string would close the script element in the browser.
    data = json.dumps(payload, ensure_ascii=False, indent=1).replace("</", "<\\/")
    return f"{before}{START}\nconst SANAD = {data};\n{END}{after}"


def read_stamp(html: str) -> dict:
    body = html.split(START)[1].split(END)[0].strip()
    return json.loads(body[len("const SANAD = "):-1].replace("<\\/", "</"))
