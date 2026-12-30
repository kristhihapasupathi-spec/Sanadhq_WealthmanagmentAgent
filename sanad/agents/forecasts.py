"""The forecast log: committed before the outcome, scored after it.

**Append-only in the database, not in Python.** SQLite triggers refuse every
UPDATE and DELETE on the table, so a forecast cannot be quietly improved after
the result is known -- not by this module, and not by a later change that
forgets the rule. A revision is a new row with a later date; both are scored.

**A forecast must be a forecast.** Freezing a figure the evidence store already
holds is refused: that would be copying the answer, and a track record padded
with copied answers is the exact thing this desk exists to prevent.

**Scoring needs a cited actual.** Until the filing that reports the outcome has
been read, a forecast is pending. The score carries the actual's page, so a
reader can check the outcome the same way as every other figure.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import List, Optional

from sanad.agents.evidence import SCALES, Fact, disagreeing
from sanad.calc.forecast import Error, forecast_error, trend

SCHEMA = """
CREATE TABLE IF NOT EXISTS forecasts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    subject       TEXT NOT NULL,
    key           TEXT NOT NULL,
    target_period TEXT NOT NULL,
    value         TEXT NOT NULL,
    unit          TEXT NOT NULL,
    made_at       TEXT NOT NULL,
    agent         TEXT NOT NULL,
    basis         TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS forecasts_frozen_update
BEFORE UPDATE ON forecasts BEGIN
    SELECT RAISE(ABORT, 'forecasts are frozen: record a revision instead');
END;
CREATE TRIGGER IF NOT EXISTS forecasts_frozen_delete
BEFORE DELETE ON forecasts BEGIN
    SELECT RAISE(ABORT, 'forecasts are frozen: they are never deleted');
END;
"""


class ForecastError(ValueError):
    """A forecast that must not be recorded or cannot be compared."""


class NotYetKnown(Exception):
    """The outcome, or the history a forecast needs, has not been read yet."""


@dataclass(frozen=True)
class Forecast:
    subject: str
    key: str
    target_period: str
    value: Decimal
    unit: str
    made_at: str          # ISO date the number was committed
    agent: str
    basis: str            # how it was made, in words a reviewer can check
    id: Optional[int] = None


@dataclass(frozen=True)
class Score:
    forecast: Forecast
    actual: Fact
    error: Error


@dataclass(frozen=True)
class TrackRecord:
    agent: str
    scored: int
    pending: int
    mean_abs_pct: Decimal
    scores: List[Score]


def _base(value: Decimal, unit: str) -> tuple:
    u = unit.strip().upper()
    return (u.split("_")[0], value * SCALES[u]) if u in SCALES else (u, value)


class ForecastStore:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self.path, timeout=10)
        self._db.execute("PRAGMA synchronous = FULL")
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)

    # -- writing -----------------------------------------------------------
    def freeze(self, f: Forecast, evidence) -> Forecast:
        try:
            date.fromisoformat(f.made_at)
        except ValueError as exc:
            raise ForecastError(f"made_at must be an ISO date, not {f.made_at!r}") from exc
        if evidence.get(f.key, f.target_period, subject=f.subject) is not None:
            raise ForecastError(
                f"{f.subject} {f.key} for {f.target_period} is already in "
                f"evidence; recording it as a forecast would be copying the "
                f"answer, not predicting it."
            )
        cur = self._db.execute(
            "INSERT INTO forecasts (subject, key, target_period, value, unit, "
            "made_at, agent, basis) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (f.subject, f.key, f.target_period, str(f.value), f.unit,
             f.made_at, f.agent, f.basis),
        )
        self._db.commit()
        return replace(f, id=cur.lastrowid)

    # -- reading -----------------------------------------------------------
    @staticmethod
    def _row(r: sqlite3.Row) -> Forecast:
        return Forecast(subject=r["subject"], key=r["key"],
                        target_period=r["target_period"], value=Decimal(r["value"]),
                        unit=r["unit"], made_at=r["made_at"], agent=r["agent"],
                        basis=r["basis"], id=r["id"])

    def all(self) -> List[Forecast]:
        return [self._row(r) for r in
                self._db.execute("SELECT * FROM forecasts ORDER BY id")]

    def as_known_at(self, as_at: str) -> List[Forecast]:
        """Point in time: only what had been committed by that date."""
        return [self._row(r) for r in self._db.execute(
            "SELECT * FROM forecasts WHERE made_at <= ? ORDER BY id", (as_at,))]

    # -- scoring -----------------------------------------------------------
    def score(self, f: Forecast, evidence) -> Score:
        actual = evidence.get(f.key, f.target_period, subject=f.subject)
        if actual is None:
            raise NotYetKnown(
                f"{f.subject} {f.key} for {f.target_period} has not been "
                f"reported in any filing read so far; the forecast is pending."
            )
        (fd, fv), (ad, av) = _base(f.value, f.unit), _base(actual.value, actual.unit)
        if fd != ad:
            raise ForecastError(
                f"forecast in {f.unit} cannot be scored against an actual in "
                f"{actual.unit}")
        return Score(forecast=f, actual=actual, error=forecast_error(fv, av))

    def track_record(self, agent: str, evidence,
                     as_at: Optional[str] = None) -> TrackRecord:
        pool = self.as_known_at(as_at) if as_at else self.all()
        scores, pending = [], 0
        for f in (x for x in pool if x.agent == agent):
            try:
                scores.append(self.score(f, evidence))
            except NotYetKnown:
                pending += 1
        if not scores:
            raise NotYetKnown(
                f"{agent} has no scored forecast yet ({pending} pending); a "
                f"track record of nothing is not reported as a good one.")
        mean = sum(s.error.pct for s in scores) / len(scores)
        return TrackRecord(agent=agent, scored=len(scores), pending=pending,
                           mean_abs_pct=mean.quantize(Decimal("0.01")),
                           scores=scores)


def forecast_from_trend(evidence, subject: str, key: str, made_at: str,
                        agent: str = "forecaster") -> Forecast:
    """Next year's figure from the last two cited years. No model involved."""
    by_year: dict = {}
    for f in evidence.all():
        if f.subject == subject and f.key == key and f.period.startswith("FY"):
            by_year.setdefault(f.period, []).append(f)
    history = []
    for period in sorted(by_year):
        copies = by_year[period]
        if disagreeing(copies):
            where = ", ".join(f"{c.value} {c.unit} ({c.doc} p{c.page})" for c in copies)
            raise ForecastError(
                f"{subject} {key} for {period} is read from documents that "
                f"disagree: {where}. Resolve that before forecasting from it.")
        # Agreeing copies are one figure; keep the most precisely printed.
        precise = min(copies, key=lambda c: (SCALES.get(c.unit.strip().upper(),
                                                       Decimal(1)), c.doc, c.page))
        history.append((period, precise))
    if len(history) < 2:
        raise NotYetKnown(
            f"a trend forecast of {subject} {key} needs two cited annual "
            f"figures; {len(history)} in evidence.")
    (p0, f0), (p1, f1) = history[-2], history[-1]
    if _base(f0.value, f0.unit)[0] != _base(f1.value, f1.unit)[0]:
        raise ForecastError(f"{p0} and {p1} are in incomparable units")
    v0, v1 = _base(f0.value, f0.unit)[1], _base(f1.value, f1.unit)[1]
    scale = v1 / f1.value if f1.value else Decimal(1)
    t = trend([(p0, v0), (p1, v1)])
    target = f"FY{int(p1[2:]) + 1}"
    return Forecast(
        subject=subject, key=key, target_period=target,
        value=t.next_value / scale, unit=f1.unit, made_at=made_at, agent=agent,
        basis=(f"{p0} {f0.value} (p{f0.page}) to {p1} {f1.value} (p{f1.page}) "
               f"is {(t.growth * 100).quantize(Decimal('0.1'))}% growth, "
               f"carried forward one year"),
    )
