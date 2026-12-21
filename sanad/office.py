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
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import quote as urlquote

from sanad.agents import weakest
from sanad.agents.brief import build_brief
from sanad.agents.router import offers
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
    if hasattr(view, "headline"):
        return {"big": f"{view.headline.value}x", "what": "net debt to EBITDA"}
    if hasattr(view, "binding_room"):
        side = "above" if view.binding_room >= 0 else "below"
        return {"big": f"{abs(view.binding_room)} points", "what": f"{side} the regulator's minimum"}
    if hasattr(view, "change"):
        return {"big": f"{view.change.opening_ratio}% → {view.change.closing_ratio}%",
                "what": "total capital ratio"}
    return {"big": f"{view.ratios.car}%", "what": "total capital ratio, rebuilt"}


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
            "value": _value(o.view), "sentence": told.sentence,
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


def _client() -> dict:
    """The invented persona, judged against the policy in force on the test date."""
    from sanad.calc.rules import run_rules
    from sanad.skills import fixtures as fx

    f, file = fx.client(), fx.client_file()
    ref = f["profile"].client_ref
    # The policy in force on the test date. The newest one was signed later, and
    # judging an earlier test against it would rewrite what was agreed.
    ips = [v for v in file.ips_history(ref) if v.signed_off_on <= f["as_at"]][-1]
    return {
        "ref": ref, "fictional": True, "asAt": day(f["as_at"].isoformat()),
        "version": ips.version, "signed": day(ips.signed_off_on.isoformat()),
        "rules": [{"code": r.code, "name": r.name,
                   "status": STATUS[r.status.value], "detail": r.detail}
                  for r in run_rules(ips.profile, fx.evidence_for(f))],
    }


def build(store, as_at: Optional[str] = None, forecasts=None, ledger=None,
          bilingual: Optional[dict] = None, limit: int = 100,
          filings: Path = Path("data/filings")) -> dict:
    subjects = sorted({f.subject for f in store.all() if f.subject})
    as_at = as_at or date.today().isoformat()
    return {
        "built": day(as_at), "facts": store.count(),
        "pages": {"spent": sum(c.pages for c in ledger or ()), "limit": limit},
        "companies": [_company(store, s, as_at, forecasts, ledger,
                               (bilingual or {}).get(s), filings) for s in subjects],
        "client": _client(),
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
