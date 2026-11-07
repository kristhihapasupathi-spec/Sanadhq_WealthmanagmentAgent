"""A hard cap on model calls, because the engine is somebody's subscription.

SANAD reads filings with headless Claude Code running on a human's existing
plan. There is no metered API key, so an overrun does not produce a surprise
invoice -- it produces a rate limit, which is worse at a demo. Either way the
cost is real and it is theirs.

Two decisions make this a budget rather than a comment:

**The ledger is on disk and the cap is cumulative.** A counter that resets
each process is not a cap; the fifth run spends the same hundred pages again.
`spent()` reads what every previous run recorded.

**It fails closed.** A damaged ledger raises rather than reporting zero spend,
because reporting zero would hand the whole budget out a second time.

The ledger is JSON Lines rather than a database so the person paying can open
it in Notepad and see where their quota went.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Union


class BudgetExceeded(Exception):
    """Raised instead of making a call that would go past the cap."""


@dataclass(frozen=True)
class Charge:
    """One recorded spend: how many pages, what for, and when."""

    pages: int
    note: str
    at: str


DEFAULT_LEDGER = Path("data/evidence/page-budget.jsonl")


class Budget:
    def __init__(self, limit: int, path: Union[str, Path] = DEFAULT_LEDGER) -> None:
        if limit < 0:
            raise ValueError(f"a page budget cannot be negative, got {limit}")
        self.limit = int(limit)
        self.path = Path(path)

    # -- reading -----------------------------------------------------------
    def ledger(self) -> List[Charge]:
        """Every charge ever recorded against this ledger, oldest first.

        Raises on a line it cannot parse. Skipping the line would understate
        the spend, and understating the spend is how a cap gets exceeded.
        """
        if not self.path.exists():
            return []

        out: List[Charge] = []
        with self.path.open(encoding="utf-8") as fh:
            for number, line in enumerate(fh, start=1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                    out.append(
                        Charge(
                            pages=int(row["pages"]),
                            note=str(row.get("note", "")),
                            at=str(row["at"]),
                        )
                    )
                except (json.JSONDecodeError, KeyError, TypeError, ValueError) as e:
                    raise ValueError(
                        f"the page-budget ledger {self.path} is damaged at line "
                        f"{number}: {e}. Refusing to report a spend of zero, "
                        f"which would hand out the whole budget again. Repair or "
                        f"delete the file deliberately."
                    ) from e
        return out

    def spent(self) -> int:
        return sum(c.pages for c in self.ledger())

    def remaining(self) -> int:
        return max(0, self.limit - self.spent())

    def affordable(self, wanted: int) -> int:
        """How many of `wanted` pages actually fit in what is left."""
        return max(0, min(int(wanted), self.remaining()))

    # -- spending ----------------------------------------------------------
    def check(self, pages: int = 1) -> None:
        """Raise unless `pages` more can be afforded. Records nothing."""
        if pages <= 0:
            raise ValueError(f"a charge must be at least one page, got {pages}")
        if pages > self.remaining():
            raise BudgetExceeded(
                f"page budget exhausted: {self.spent()} of {self.limit} pages "
                f"already spent, so {pages} more cannot be read "
                f"({self.remaining()} left). Raise the limit deliberately if "
                f"more quota is meant to be spent."
            )

    def charge(self, pages: int = 1, note: str = "") -> None:
        """Record a spend, or raise and record nothing."""
        self.check(pages)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        row = {
            "pages": int(pages),
            "note": note,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    # -- for humans --------------------------------------------------------
    def summary(self) -> str:
        return f"{self.spent()} of {self.limit} pages spent, {self.remaining()} left"
