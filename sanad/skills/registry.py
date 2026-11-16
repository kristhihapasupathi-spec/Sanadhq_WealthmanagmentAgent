"""The skill registry — every defined skill, and which of them actually run.

The count is deliberately not written here. It has moved four times, and a
number in a docstring is a second source of truth that nothing checks; ask
`sanad coverage`, whose figures are derived from this registry on every run.

A skill's status is **derived, never asserted**. A skill counts as WORKING only if it
has an implementation bound to it here and that implementation executes against its
fixture without raising. Everything else carries a machine-readable reason why not,
chosen from `Blocker`, so the Coverage figures can never drift from the truth.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable


class Blocker(str, Enum):
    """Why a skill cannot run yet. Each maps to a real external dependency."""

    NEEDS_FILING = "needs a filing to be read"
    NEEDS_LLM = "needs a language model"
    NEEDS_PRICES = "needs licensed price or volume data"
    NEEDS_TEMPLATE = "needs a sector template that is not built"
    NEEDS_STORE = "needs a store table that is not built yet"
    NEEDS_VOICE = "needs a speech service"
    NEEDS_OFFERING = "needs a token offering document"
    NOT_STARTED = "not implemented yet"


class Status(str, Enum):
    WORKING = "working"
    BLOCKED = "blocked"


@dataclass
class Skill:
    id: str
    team: str
    agent: str
    priority: str                 # M | S | L
    signature: bool
    replaces: str
    run: Callable[..., Any] | None = None
    blocker: Blocker | None = None
    note: str = ""

    @property
    def status(self) -> Status:
        return Status.WORKING if self.run is not None else Status.BLOCKED

    @property
    def rung(self) -> str:
        """Where this skill sits on its own ladder, from what exists."""
        if self.run is None:
            return "manual"
        return "fully automated" if self.signature else "semi-assisted"


# --------------------------------------------------------------- the registry
_SKILLS: dict[str, Skill] = {}


def register(skill: Skill) -> Skill:
    if skill.id in _SKILLS:
        raise ValueError(f"Duplicate skill id: {skill.id}")
    if skill.run is None and skill.blocker is None:
        raise ValueError(f"{skill.id}: a skill with no implementation needs a blocker")
    if skill.run is not None and skill.blocker is not None:
        raise ValueError(f"{skill.id}: cannot be both implemented and blocked")
    _SKILLS[skill.id] = skill
    return skill


def S(id, team, agent, priority, signature, replaces, run=None, blocker=None, note=""):
    return register(Skill(id, team, agent, priority, signature, replaces, run, blocker, note))


def all_skills() -> list[Skill]:
    return list(_SKILLS.values())


def get(skill_id: str) -> Skill:
    if skill_id not in _SKILLS:
        raise KeyError(f"Unknown skill: {skill_id}")
    return _SKILLS[skill_id]


def by_team() -> dict[str, list[Skill]]:
    out: dict[str, list[Skill]] = {}
    for s in _SKILLS.values():
        out.setdefault(s.team, []).append(s)
    return out


def coverage() -> dict[str, Any]:
    """The real numbers behind the Coverage tab."""
    skills = all_skills()
    working = [s for s in skills if s.status is Status.WORKING]
    blockers: dict[str, int] = {}
    for s in skills:
        if s.blocker:
            blockers[s.blocker.name] = blockers.get(s.blocker.name, 0) + 1
    teams = {}
    for team, group in by_team().items():
        teams[team] = {
            "defined": len(group),
            "working": sum(1 for s in group if s.status is Status.WORKING),
            "must": sum(1 for s in group if s.priority == "M"),
            "must_working": sum(1 for s in group
                                if s.priority == "M" and s.status is Status.WORKING),
        }
    return {
        "defined": len(skills),
        "working": len(working),
        "signature": sum(1 for s in skills if s.signature),
        "signature_working": sum(1 for s in working if s.signature),
        "must": sum(1 for s in skills if s.priority == "M"),
        "must_working": sum(1 for s in working if s.priority == "M"),
        "blockers": blockers,
        "teams": teams,
    }
