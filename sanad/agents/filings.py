"""The Filings Reader agent.

One page at a time: show the model the text, ask what financial facts are on it,
and keep only those whose quoted sentence is really there. The page number is set
by this code, not by the model, so a citation cannot be invented -- only a quote
can, and a quote is checked against the page.

The model never does arithmetic and never sees a formula. It reports what the
filing says. `fin.calc` does the rest.

The agent also corrects itself. A real run against page 13 of Aldar's FY2025
results presentation came back in the model's own schema with no quotes at all;
rather than silently dropping the page, the reader tells the model exactly what
it refused and asks once more. That exchange is counted, because a system that
hides its retries is not auditable.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, List, Mapping, Optional, Tuple

from sanad.agents.budget import Budget, BudgetExceeded
from sanad.agents.evidence import CitationError, EvidenceStore, Fact
from sanad.agents.llm import Model, ModelError
from sanad.agents.pdfpages import read_pages

AGENT = "filings-reader"

KEY_FIELDS = ("key", "metric", "name", "label", "item")

SCHEMA = """Each element of the array must be exactly this shape:
  {"key": "snake_case_name",
   "value": "the number exactly as printed, no commas, no units, no ranges.
             Do not convert it. If the table is headed AED '000 report the
             printed number with unit AED_000; if headed AED mn report it
             with AED_MN. Rescaling is arithmetic, and the calculator does
             the arithmetic, not you. 202,907 under AED '000 is
             value 202907, unit AED_000 -- never 202.907 AED_MN. Dollar
             figures keep their currency: a table headed (in millions) with
             $ amounts is USD_MN. Never convert between currencies.",
   "unit": "AED_BN|AED_MN|AED_000|AED|USD_BN|USD_MN|USD_000|USD|PERCENT|TIMES|YEARS|RATIO",
   "period": "FY2025|FY2024|H1-2025|Q4-2025|AT-2025-12-31",
   "quote": "text copied verbatim from the page, 10-200 characters",
   "note": "optional short caveat, e.g. excludes hybrid notes"}

The "quote" field is not optional. An entry without a quote is discarded unread,
because there is no way to check it. One number per entry: never a list."""

SYSTEM = f"""You are a filings reader inside a financial analysis system.

You are shown the text of ONE page of a company filing. Report the financial facts
stated on that page, and nothing else.

Rules you must follow:
- Report only figures printed on this page. If the page has none, return [].
- Never calculate, infer, convert or estimate. If the page says 11.1, report 11.1.
- The quote must be copied VERBATIM from the page text, long enough to locate the
  figure. A quote that is not on the page is discarded and counted against you.
- Do not report a figure whose period you cannot see on the page.
- Record a caveat printed on the page in the note field -- for example that a
  ratio excludes hybrid notes, or excludes IFRS 16 lease liabilities. These
  caveats change the arithmetic downstream, so losing one is an error.

{SCHEMA}

Use these stable keys where they fit: total_debt, gross_debt, net_debt, cash,
cash_and_cash_equivalents, operating_income, depreciation_and_amortization,
short_term_debt, commercial_paper, current_portion_of_long_term_debt, long_term_debt,
total_assets,
total_equity, ebitda, interest_expense, net_profit, revenue, lease_liability,
sukuk_outstanding, bank_debt, hybrid_notes, gross_debt_to_total_assets,
net_debt_to_ebitda, ebitda_to_interest, average_debt_maturity, cost_of_debt.

Reply with a JSON array only. No prose before or after it."""

PROMPT = """Document: {doc}
Page: {page}

--- page {page} text begins ---
{text}
--- page {page} text ends ---

{schema}

Report the financial facts stated on page {page}. JSON array only."""

RETRY = """Your previous answer for page {page} of {doc} was refused in full.

What was wrong with it:
{complaints}

{schema}

Here is page {page} again:

--- page {page} text begins ---
{text}
--- page {page} text ends ---

Answer again, in exactly the shape above. JSON array only."""


@dataclass
class Rejection:
    key: str
    reason: str
    raw: str = ""
    page: int = 0


@dataclass
class Extraction:
    store: EvidenceStore
    facts: List[Fact] = field(default_factory=list)
    rejected: List[Rejection] = field(default_factory=list)
    pages_read: int = 0
    model_calls: int = 0
    retries: int = 0
    stopped_on_budget: bool = False

    @property
    def rejection_rate(self) -> Optional[float]:
        seen = len(self.facts) + len(self.rejected)
        return None if not seen else len(self.rejected) / seen


def _json_array(text: str) -> Optional[list]:
    """Pull the first JSON array out of a reply, tolerating fences and prose."""
    fenced = re.search(r"```(?:json)?\s*(.+?)```", text, re.S)
    body = fenced.group(1) if fenced else text
    start, end = body.find("["), body.rfind("]")
    if start == -1 or end <= start:
        return None
    try:
        parsed = json.loads(body[start : end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, list) else None


def _snake(label: str) -> str:
    """Turn a prose label into a stable key: 'Bank debt - drawn' -> bank_debt_drawn."""
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", label.strip().lower())).strip("_")


def _key_of(item: Mapping[str, Any]) -> str:
    """Models drift to their own field names. Accept the common ones."""
    for f in KEY_FIELDS:
        if str(item.get(f, "")).strip():
            return _snake(str(item[f]))
    return ""


class FilingsReader:
    """An agent. Give it pages, get back checked facts and an honest list of misses."""

    def __init__(
        self,
        model: Model,
        max_retries: int = 1,
        budget: Optional[Budget] = None,
    ) -> None:
        self.model = model
        self.max_retries = max_retries
        # Opt-in. Fixtures and tests drive the reader with no cap; a live run
        # against someone's subscription always passes one.
        self.budget = budget

    # -- entry points ------------------------------------------------------
    def read(
        self,
        path: str | Path,
        first: int = 1,
        last: Optional[int] = None,
        store: Optional[EvidenceStore] = None,
    ) -> Extraction:
        pages = read_pages(path, first=first, last=last)
        return self.read_pages(pages, doc=Path(path).name, store=store)

    def read_pages(
        self,
        pages: Mapping[int, str],
        doc: str,
        store: Optional[EvidenceStore] = None,
    ) -> Extraction:
        out = Extraction(store=store or EvidenceStore())
        for page in sorted(pages):
            if not pages[page].strip():
                out.pages_read += 1
                continue  # never shown to the model, so never charged
            if self.budget is not None and self.budget.remaining() < 1:
                # Stop here and keep what the quota already paid for. Raising
                # would throw away verified facts that have already been bought.
                out.stopped_on_budget = True
                break
            out.pages_read += 1
            self._read_one(page, doc, pages, out)
        return out

    # -- one page ----------------------------------------------------------
    def _read_one(
        self, page: int, doc: str, pages: Mapping[int, str], out: Extraction
    ) -> None:
        prompt = PROMPT.format(doc=doc, page=page, text=pages[page], schema=SCHEMA)
        for attempt in range(self.max_retries + 1):
            reply = self._ask(prompt, page, out, doc)
            if reply is None:
                return
            items = _json_array(reply)
            if items is None:
                out.rejected.append(
                    Rejection(
                        key="",
                        reason="the model's reply could not be parsed as a JSON array",
                        raw=reply[:300],
                        page=page,
                    )
                )
                return
            kept, refused = self._sift(items, page, doc, pages, out)
            # Nothing accepted, but the model did offer entries: challenge it once.
            if kept or not refused or attempt == self.max_retries:
                return
            out.retries += 1
            prompt = RETRY.format(
                doc=doc,
                page=page,
                text=pages[page],
                schema=SCHEMA,
                complaints="\n".join(f"- {r}" for r in refused[:8]),
            )

    def _ask(
        self, prompt: str, page: int, out: Extraction, doc: str = ""
    ) -> Optional[str]:
        if self.budget is not None:
            try:
                # Charge before the call, not after. A call that happened but
                # went unrecorded is quota spent off the books.
                self.budget.charge(1, note=f"{doc} page {page}")
            except BudgetExceeded:
                out.stopped_on_budget = True
                return None
        try:
            reply = self.model.ask(SYSTEM, prompt)
        except ModelError as e:
            out.rejected.append(Rejection(key="", reason=f"model failed: {e}", page=page))
            return None
        out.model_calls += 1
        return reply

    def _sift(
        self,
        items: list,
        page: int,
        doc: str,
        pages: Mapping[int, str],
        out: Extraction,
    ) -> Tuple[int, List[str]]:
        kept = 0
        refused: List[str] = []
        for item in items:
            ok, reason = self._accept(item, page, doc, pages, out)
            if ok:
                kept += 1
            elif reason:
                refused.append(reason)
        return kept, refused

    def _accept(
        self,
        item: Any,
        page: int,
        doc: str,
        pages: Mapping[int, str],
        out: Extraction,
    ) -> Tuple[bool, str]:
        def refuse(key: str, reason: str, raw: str = "") -> Tuple[bool, str]:
            out.rejected.append(Rejection(key=key, reason=reason, raw=raw, page=page))
            return False, reason

        if not isinstance(item, dict):
            return refuse("", "entry was not a JSON object", str(item)[:200])
        key = _key_of(item)
        if not key:
            return refuse("", "entry had no key field naming the figure", str(item)[:200])
        quote = str(item.get("quote", "")).strip()
        if not quote:
            return refuse(
                key, f"entry for {key} had no quote, so nothing could be checked"
            )
        raw_value = item.get("value", "")
        if isinstance(raw_value, (list, dict)):
            return refuse(
                key,
                f"value for {key} was a list, not a single number",
                str(raw_value)[:120],
            )
        try:
            value = Decimal(str(raw_value).replace(",", "").strip())
        except (InvalidOperation, ValueError):
            return refuse(key, f"value {str(raw_value)[:40]!r} for {key} is not a number")

        fact = Fact(
            key=key,
            value=value,
            unit=str(item.get("unit", "")).strip() or "UNKNOWN",
            period=str(item.get("period", "")).strip() or "UNKNOWN",
            doc=doc,
            page=page,
            quote=quote,
            agent=AGENT,
            note=str(item.get("note", "")).strip(),
        )
        try:
            out.store.add(fact, pages)
        except CitationError as e:
            return refuse(key, str(e), quote[:200])
        out.facts.append(fact)
        return True, ""
