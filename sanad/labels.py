"""Plain-language names for what SANAD stores in machine form.

Internally a balance-sheet date is `AT-2025-12-31` and a figure is a key such
as `total_cet1_capital`: they sort, compare and match exactly, and the graded
questions and the publish gate rely on that. A reader should see "31 Dec 2025"
and "CET1 capital". This module is the one place that translation happens, and
it only ever renames: it never changes a number, and never drops what a
refusal says is missing.
"""

from __future__ import annotations

import re
from datetime import date

_AT = re.compile(r"\bAT-(\d{4})-(\d{2})-(\d{2})\b")

# The conventional names, as a bank analyst would write them.
FIGURES = {
    "total_cet1_capital": "CET1 capital",
    "total_additional_tier1_capital": "Additional Tier 1 capital",
    "total_tier2_capital": "Tier 2 capital",
    "rwa_credit_risk": "credit risk-weighted assets",
    "rwa_market_risk": "market risk-weighted assets",
    "rwa_operational_risk": "operational risk-weighted assets",
    "rwa_total": "total risk-weighted assets",
    "cet1_ratio": "CET1 ratio",
    "at1_ratio": "AT1 ratio",
    "tier1_capital_ratio": "Tier 1 ratio",
    "capital_adequacy_ratio": "capital adequacy ratio",
    "total_capital_adequacy_ratio": "total capital adequacy ratio",
    "cbuae_minimum_cet1_ratio": "CBUAE minimum CET1 ratio",
    "cbuae_minimum_t1_ratio": "CBUAE minimum Tier 1 ratio",
    "cbuae_minimum_car": "CBUAE minimum total capital ratio",
    "total_debt": "total debt",
    "outstanding_subordinated_hybrid_notes": "subordinated hybrid notes",
    "free_unrestricted_cash": "free unrestricted cash",
    "ebitda": "EBITDA",
    "net_profit_after_tax": "net profit after tax",
    "net_profit_total": "net profit",
}

_ACRONYMS = {"cet1": "CET1", "at1": "AT1", "rwa": "RWA", "cbuae": "CBUAE",
             "ebitda": "EBITDA", "car": "CAR", "eps": "EPS", "ifrs": "IFRS",
             "nav": "NAV", "aed": "AED", "jv": "JV", "jvs": "JVs"}

# A key: lower-case words joined by underscores, not part of a file name.
_KEY = re.compile(r"(?<![\w.-])[a-z0-9]+(?:_[a-z0-9]+)+(?![\w.-])")


def when(period: str) -> str:
    """`AT-2025-12-31` as 31 Dec 2025; anything else unchanged."""
    m = _AT.fullmatch(period)
    if not m:
        return period
    d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return f"{d.day} {d.strftime('%b')} {d.year}"


def day(iso: str) -> str:
    """An ISO date such as 2026-12-09 as 9 Dec 2026; anything else unchanged."""
    try:
        d = date.fromisoformat(iso)
    except (TypeError, ValueError):
        return iso
    return f"{d.day} {d.strftime('%b')} {d.year}"


def figure(key: str) -> str:
    if key in FIGURES:
        return FIGURES[key]
    return " ".join(_ACRONYMS.get(w, w) for w in key.split("_"))


def plain(text: str) -> str:
    """Rewrite dates and figure keys in a sentence; leave every number alone."""
    text = _AT.sub(lambda m: when(m.group(0)), text)
    return _KEY.sub(lambda m: figure(m.group(0)), text)
