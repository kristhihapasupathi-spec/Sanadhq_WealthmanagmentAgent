"""Execute skills and report, honestly, which ones actually work."""

from __future__ import annotations

import traceback
from dataclasses import dataclass
from typing import Any

from sanad.skills.registry import Skill, Status, all_skills, get


@dataclass
class RunResult:
    skill: str
    ok: bool
    value: Any = None
    error: str = ""
    blocked: str = ""

    @property
    def label(self) -> str:
        if self.blocked:
            return "BLOCKED"
        return "PASS" if self.ok else "FAIL"


def run_skill(skill_id: str) -> RunResult:
    s = get(skill_id)
    if s.run is None:
        return RunResult(s.id, False, blocked=(s.blocker.value if s.blocker else "no reason given"))
    try:
        return RunResult(s.id, True, value=s.run())
    except Exception as exc:                      # a skill that raises has not worked
        return RunResult(s.id, False, error=f"{type(exc).__name__}: {exc}",
                         value=traceback.format_exc(limit=3))


def run_all() -> list[RunResult]:
    return [run_skill(s.id) for s in all_skills()]


def verify() -> dict:
    """Every skill claiming to work must actually execute. Used by the test suite."""
    results = run_all()
    failures = [r for r in results if not r.ok and not r.blocked]
    claimed = sum(1 for s in all_skills() if s.status is Status.WORKING)
    return {
        "total": len(results),
        "claimed_working": claimed,
        "actually_ran": sum(1 for r in results if r.ok),
        "blocked": sum(1 for r in results if r.blocked),
        "failures": [(r.skill, r.error) for r in failures],
    }
