"""The evidence store, on disk.

The in-memory store in `evidence.py` proves the citation rule. This one makes the
evidence outlive the run, which is what every skill that compares *then* with *now*
depends on: forecast scoring, restatement tracking, the publish gate.

Two properties matter beyond persistence:

**Re-running the reader must not inflate anything.** A fact is identified by its
content -- key, period, value, unit, document, page, quote and the agent that read
it. Reading the same page twice records one fact, not two, so the count on the
Coverage screen means something.

**History is kept, not overwritten.** When a figure changes, the old value stays
visible. A system that silently replaces last week's number cannot be audited, and
restatement tracking is impossible without the trail.
"""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Iterable, List, Mapping, Optional

from sanad.agents.evidence import (
    Conflict,
    Fact,
    disagreeing,
    verify_citation,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS facts (
    fingerprint TEXT PRIMARY KEY,
    subject     TEXT NOT NULL DEFAULT '',
    key         TEXT NOT NULL,
    period      TEXT NOT NULL,
    value       TEXT NOT NULL,
    unit        TEXT NOT NULL,
    doc         TEXT NOT NULL,
    page        INTEGER NOT NULL,
    quote       TEXT NOT NULL,
    agent       TEXT NOT NULL,
    note        TEXT NOT NULL DEFAULT '',
    stored_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS facts_by_subject ON facts (subject, key, period);
"""


@dataclass
class Entry:
    """A fact and when it was recorded."""

    fact: Fact
    stored_at: str


def _fingerprint(f: Fact) -> str:
    raw = "\x1f".join(
        [f.subject, f.key, f.period, str(f.value), f.unit, f.doc,
         str(f.page), f.quote, f.agent]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class SqliteEvidenceStore:
    """Same contract as `EvidenceStore`, durable, with a history."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self.path, timeout=10)
        self._db.execute("PRAGMA synchronous = FULL")
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)
        self._db.commit()

    # -- writing -----------------------------------------------------------
    def add(self, fact: Fact, pages: Mapping[int, str]) -> Fact:
        """Store a fact, or raise `CitationError` and store nothing."""
        verify_citation(fact, pages)
        self._db.execute(
            "INSERT OR IGNORE INTO facts (fingerprint, subject, key, period, "
            "value, unit, doc, page, quote, agent, note, stored_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                _fingerprint(fact),
                fact.subject,
                fact.key,
                fact.period,
                str(fact.value),
                fact.unit,
                fact.doc,
                fact.page,
                fact.quote,
                fact.agent,
                fact.note,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ),
        )
        self._db.commit()
        return fact

    # -- reading -----------------------------------------------------------
    def _rows(self, where: str = "", args: tuple = ()) -> List[sqlite3.Row]:
        sql = "SELECT * FROM facts"
        if where:
            sql += f" WHERE {where}"
        sql += " ORDER BY stored_at, rowid"
        return list(self._db.execute(sql, args))

    @staticmethod
    def _fact(row: sqlite3.Row) -> Fact:
        return Fact(
            key=row["key"],
            value=Decimal(row["value"]),
            unit=row["unit"],
            period=row["period"],
            doc=row["doc"],
            page=row["page"],
            quote=row["quote"],
            agent=row["agent"],
            note=row["note"],
            subject=row["subject"],
        )

    def get(self, key: str, period: str, subject: str = "") -> Optional[Fact]:
        rows = self._rows(
            "subject = ? AND key = ? AND period = ?", (subject, key, period)
        )
        return self._fact(rows[0]) if rows else None

    def all(self) -> Iterable[Fact]:
        return [self._fact(r) for r in self._rows()]

    def count(self) -> int:
        return int(self._db.execute("SELECT COUNT(*) FROM facts").fetchone()[0])

    def history(self, key: str, period: str, subject: str = "") -> List[Entry]:
        """Every recorded value for this figure, oldest first."""
        return [
            Entry(fact=self._fact(r), stored_at=r["stored_at"])
            for r in self._rows(
                "subject = ? AND key = ? AND period = ?", (subject, key, period)
            )
        ]

    def subjects(self) -> List[tuple]:
        """Every (company, figure, period) the store holds something about."""
        rows = self._db.execute(
            "SELECT DISTINCT subject, key, period FROM facts "
            "ORDER BY subject, key, period"
        )
        return [(r["subject"], r["key"], r["period"]) for r in rows]

    # -- judgements --------------------------------------------------------
    def conflicts(self) -> List[Conflict]:
        """Where agents genuinely disagree, once units are accounted for."""
        out = []
        for subject, key, period in self.subjects():
            facts = [
                self._fact(r)
                for r in self._rows(
                    "subject = ? AND key = ? AND period = ?",
                    (subject, key, period),
                )
            ]
            if disagreeing(facts):
                out.append(
                    Conflict(key=key, period=period, subject=subject, facts=facts)
                )
        return out

    def restated(self, key: str, period: str, subject: str = "") -> bool:
        """True when a later document reports a different amount for the same figure.

        A second source agreeing is confirmation, not a restatement. A second
        source disagreeing is the thing an analyst must be told about.
        """
        entries = self.history(key, period, subject=subject)
        if len(entries) < 2:
            return False
        docs = {e.fact.doc for e in entries}
        return disagreeing(e.fact for e in entries) and len(docs) > 1
