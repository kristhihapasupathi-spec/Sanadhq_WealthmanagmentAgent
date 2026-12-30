"""Who may decide what.

SANAD has no sign-in yet, so a role is declared rather than proven, and the
decision log says so. What this module does enforce is the separation of
duties a regulator expects to see: the person who raised a client breach list
is not the only kind of person who can clear it, page spending is an operator
matter, and an evidence dispute is settled by compliance, not by whoever is
in a hurry. A role outside the table can decide nothing.

In demo mode nobody can decide anything: the public app shows the decision
form, says why it is locked, and writes nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, FrozenSet, Optional

from sanad import config

ADVISER = "Adviser"
COMPLIANCE = "Compliance reviewer"
COMMITTEE = "Investment Committee member"
OPERATOR = "Operator"
ROLES = (ADVISER, COMPLIANCE, COMMITTEE, OPERATOR)

# Approval kind -> the roles allowed to decide it.
PERMISSIONS: Dict[str, FrozenSet[str]] = {
    "Evidence dispute": frozenset({COMPLIANCE, OPERATOR}),
    "Answer sign-off": frozenset({COMPLIANCE, COMMITTEE}),
    "Client breach list": frozenset({ADVISER, COMPLIANCE}),
    "Page spend": frozenset({OPERATOR}),
}


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    reason: str = ""


def can_decide(role: str, kind: str, demo: Optional[bool] = None) -> Verdict:
    """Whether `role` may record a decision on an approval of `kind`."""
    if config.DEMO if demo is None else demo:
        return Verdict(False, "This is the public demo: decisions are shown but not recorded.")
    if role not in ROLES:
        return Verdict(False, f"'{role}' is not a SANAD role.")
    allowed = PERMISSIONS.get(kind)
    if allowed is None:
        return Verdict(False, f"No role is allowed to decide '{kind}' yet; it needs a rule first.")
    if role not in allowed:
        return Verdict(False, f"A {role.lower()} cannot decide this. It needs: "
                              + " or ".join(sorted(r.lower() for r in allowed)) + ".")
    return Verdict(True)


def who_can(kind: str) -> str:
    allowed = PERMISSIONS.get(kind, frozenset())
    return ", ".join(sorted(allowed)) or "nobody yet"
