"""Hold-out test: hide the latest year, predict it, check it against the filing.

The live forecast log (`forecasts.py`) is the real test, but its outcomes arrive
only when the next filings do. This answers the question a reviewer asks today:
*has the method worked before?*

For every money figure with at least three cited annual values, the latest year
is removed from what the forecaster can see. The unchanged `forecast_from_trend`
predicts it from the two years before, and the prediction is scored against the
cited actual. The same miss is measured for the simplest rule there is, "same as
last year", so the result says whether the method beats doing nothing.

**What this is not.** The earlier years usually come from the same document as
the actual (an annual report prints comparatives), so this is a hold-out test on
figures as later reported, not a record of predictions made at the time. It is
never written to the forecast log and never shown as one. Figures that are zero
or negative are skipped and counted, because a growth rate from a loss means
nothing; so are figures whose copies disagree.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List

from sanad.agents.evidence import Fact, currency_of
from sanad.agents.forecasts import ForecastError, NotYetKnown, _base, forecast_from_trend
from sanad.calc.forecast import forecast_error

FY = re.compile(r"FY\d{4}")
CLOSE = Decimal(10)   # "within 10%" of the actual


@dataclass(frozen=True)
class Trial:
    subject: str
    key: str
    target: str
    predicted: Decimal       # in the actual's printed unit
    actual: Fact
    previous: Fact
    trend_miss: Decimal      # % of the actual
    same_miss: Decimal       # % of the actual, for "same as last year"
    basis: str

    @property
    def beat_baseline(self) -> bool:
        return self.trend_miss < self.same_miss


@dataclass
class HoldoutReport:
    trials: List[Trial]
    skipped: Dict[str, int] = field(default_factory=dict)

    @property
    def tested(self) -> int:
        return len(self.trials)

    def median(self, which: str = "trend") -> Decimal:
        attr = "trend_miss" if which == "trend" else "same_miss"
        return Decimal(str(statistics.median(getattr(t, attr) for t in self.trials))).quantize(Decimal("0.1"))

    def within(self, which: str = "trend") -> int:
        attr = "trend_miss" if which == "trend" else "same_miss"
        return sum(getattr(t, attr) <= CLOSE for t in self.trials)

    @property
    def beat(self) -> int:
        return sum(t.beat_baseline for t in self.trials)

    def by_subject(self) -> Dict[str, "HoldoutReport"]:
        out: Dict[str, List[Trial]] = defaultdict(list)
        for t in self.trials:
            out[t.subject].append(t)
        return {s: HoldoutReport(ts) for s, ts in sorted(out.items())}

    def sentence(self) -> str:
        return (f"Hold-out test on {self.tested} cited figures: the trend forecast missed by "
                f"{self.median('trend')}% at the median, against {self.median('same')}% for "
                f"'same as last year'; {self.within('trend')} of {self.tested} landed within "
                f"{CLOSE}% of the filed figure ({self.within('same')} for the baseline).")


class _Hidden:
    """The evidence a forecaster may see: everything except the year being tested."""

    def __init__(self, facts: List[Fact]) -> None:
        self._facts = facts

    def all(self):
        return self._facts


def _one(copies: List[Fact]) -> Fact:
    return sorted(copies, key=lambda f: (f.doc, f.page))[0]


def holdout(store) -> HoldoutReport:
    facts = list(store.all())
    series: Dict[tuple, List[Fact]] = defaultdict(list)
    for f in facts:
        if FY.fullmatch(f.period):
            series[(f.subject, f.key)].append(f)

    trials: List[Trial] = []
    skipped: Counter = Counter()
    for (subject, key), fs in sorted(series.items()):
        years = sorted({f.period for f in fs})
        if len(years) < 3 or not currency_of(fs[0].unit):
            continue
        target = years[-1]
        seen = _Hidden([f for f in facts if not (
            f.subject == subject and f.key == key and f.period >= target)])
        try:
            fc = forecast_from_trend(seen, subject, key, made_at="hold-out", agent="hold-out test")
        except ForecastError:
            skipped["copies disagree or units differ"] += 1
            continue
        except (NotYetKnown, ValueError):
            skipped["growth from zero is undefined"] += 1
            continue
        actual = _one([f for f in fs if f.period == target])
        previous = _one([f for f in fs if f.period == years[-2]])
        (pc, pv), (ac, av), (bc, bv) = (_base(fc.value, fc.unit), _base(actual.value, actual.unit),
                                        _base(previous.value, previous.unit))
        if pc != ac or bc != ac:
            skipped["copies disagree or units differ"] += 1
            continue
        if av <= 0 or bv <= 0:
            skipped["zero or negative (a loss or an outflow)"] += 1
            continue
        scale = av / actual.value
        trials.append(Trial(
            subject=subject, key=key, target=target,
            predicted=(pv / scale).quantize(Decimal(1)),
            actual=actual, previous=previous,
            trend_miss=forecast_error(pv, av).pct,
            same_miss=forecast_error(bv, av).pct,
            basis=fc.basis,
        ))
    return HoldoutReport(trials=trials, skipped=dict(skipped))
