"""Who answers to whom, and what each layer is actually for.

SANAD ran flat for its first seventy-five skills: nine agent roles, all of them
effectively answering to the Coordinator. Flat is right at nine. It breaks at
two points, and both are now in front of us:

*Two desks want the same thing.* Wealth Management and the Tokenization Desk
both want model-call quota out of one capped budget. Flat has no answer to
that except whoever asks first.

*Two desks disagree in public.* Wealth says a tokenized building suits a
client; Quality says the valuation behind it is unsupported. Somebody has to
decide, and it cannot be either of them.

So this adds two layers, and no more. The rule applied throughout is that **a
layer must make a decision nobody below it can make.** Anything else is a
handoff, and every handoff is latency plus one more place for a figure to get
corrupted on its way to a client.

The structure
-------------

    Investment Committee                   [the Committee Room is its table]
    |
    +-- Chief Investment Officer ...... owns the budget and the running order
    |   +-- Head of Research ............ filings, research, forecast, market
    |   +-- Head of Wealth Management ................... wealth
    |   +-- Head of Digital Assets ................ tokenization
    |
    +-- Chief Risk & Compliance Officer ....... owns the gate
        +-- Head of Quality Control ...................... quality

Why the risk officer is not under the investment officer
--------------------------------------------------------

Because the two decisions above are in tension. The officer who wants output
must not be the officer who approves output; if the Risk officer reported to
the Investment officer the veto would be worth exactly nothing, which is the
whole reason the separation is required of regulated firms in the first place.
`test_the_gate_holder_does_not_report_to_the_production_officer` holds this
open.

There is no Managing Director above the two of them, and that is deliberate.
A seat whose only power was "decide what to look at first" did not make a
decision the CIO could not make, and the rule in this module is that a layer
must make a decision nobody below it can make. What a single person cannot do
is settle a dispute between the CIO and the Risk officer while being neither
of them -- so that, and only that, sits above them, as a committee.

One consequence is worth stating plainly, because it is what makes the
separation real rather than nominal: **the gate costs no model quota.**
`publish_gate` is deterministic Python. So the officer who controls the budget
cannot weaken the officer who controls the gate by starving it, which is the
usual way an independent function gets quietly defunded.

Every authority here names code that already runs. An officer whose power is
not backed by a mechanism is decoration, and decoration is how an org chart
begins to lie about the system it describes.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional


class Level(str, Enum):
    HEAD = "head"
    OFFICER = "officer"
    MANAGER = "manager"


class Authority(str, Enum):
    """A power that spans departments. There are only four."""

    ALLOCATION = "decides what the budget is spent on"
    PUBLISH_GATE = "decides what may be published"
    PLANNING = "decides what gets looked at first"
    ESCALATION = "settles a disagreement the officers cannot settle"


@dataclass(frozen=True)
class Person:
    id: str
    title: str
    level: Level
    reports_to: Optional[str] = None
    authorities: tuple = ()
    mechanisms: tuple = ()      # dotted paths to the code that backs the power
    remit: str = ""


@dataclass(frozen=True)
class Department:
    id: str
    name: str
    manager: str
    remit: str = ""


# ----------------------------------------------------------------- the people
_PEOPLE: List[Person] = [
    Person(
        id="ic", title="Investment Committee", level=Level.HEAD,
        reports_to=None,
        authorities=(Authority.ESCALATION,),
        mechanisms=("sanad.agents.coordinator.route_challenge",),
        remit="Not a manager and not a desk: the only body that can settle a "
              "disagreement between the two officers while being neither of "
              "them. It has no staff and no department, because a chair with "
              "staff competes with the officers it is meant to arbitrate.",
    ),
    Person(
        id="cio", title="Chief Investment Officer", level=Level.OFFICER,
        reports_to="ic",
        authorities=(Authority.ALLOCATION, Authority.PLANNING),
        mechanisms=("sanad.agents.budget.Budget",
                    "sanad.agents.coordinator.stop_or_continue",
                    "sanad.agents.scout.plan_investigation"),
        remit="Heads the investment side of the firm. Owns the page budget, "
              "the coverage universe and the running order: what we research, "
              "for whom, in what sequence, and when to stop spending on a "
              "question. Everything client-facing reports here.",
    ),
    Person(
        id="crco", title="Chief Risk & Compliance Officer", level=Level.OFFICER,
        reports_to="ic",
        authorities=(Authority.PUBLISH_GATE,),
        mechanisms=("sanad.agents.coordinator.publish_gate",
                    "sanad.agents.evidence.disagreeing"),
        remit="Holds the veto. Nothing leaves the building that the evidence "
              "does not support. Reports to the Committee rather than to the "
              "CIO, and costs no model quota to run, so the veto can be "
              "neither overruled by the officer it blocks nor starved of the "
              "budget that officer controls.",
    ),
    Person(
        id="head-research", title="Head of Research", level=Level.MANAGER,
        reports_to="cio",
        remit="Runs the evidence factory: read the filing, verify the "
              "citation, compute the ratio, price the instrument. Serves "
              "every desk and recommends to none.",
    ),
    Person(
        id="head-wealth", title="Head of Wealth Management", level=Level.MANAGER,
        reports_to="cio",
        remit="Owns the client relationship, the investment policy statement "
              "and the suitability record. Consumes the factory's evidence "
              "and never re-derives it.",
    ),
    Person(
        id="head-digital", title="Head of Digital Assets", level=Level.MANAGER,
        reports_to="cio",
        remit="Owns tokenized and other non-traditional wrappers. Checks "
              "that what a token claims matches what the sponsor filed.",
    ),
    Person(
        id="head-quality", title="Head of Quality Control", level=Level.MANAGER,
        reports_to="crco",
        remit="Recalculates independently and raises conflicts. Reports away "
              "from the desks it checks.",
    ),
]

# ------------------------------------------------------------ the departments
_DEPARTMENTS: List[Department] = [
    Department("filings", "Filings Room", "head-research",
               "Turn a PDF into cited facts."),
    Department("research", "Research Lab", "head-research",
               "Turn cited facts into analysis."),
    Department("forecast", "Forecast Desk", "head-research",
               "Commit to a number before the outcome is known, then score it."),
    Department("market", "Market, Funds & Sharia", "head-research",
               "Screen liquidity, ownership limits and Sharia compliance."),
    Department("quality", "Quality Control", "head-quality",
               "Prove the number again by another route, or block it."),
    Department("wealth", "Wealth Management", "head-wealth",
               "Match verified evidence to a client's stated policy, and "
               "report in the client's own language."),
    Department("tokenization", "Tokenization Desk", "head-digital",
               "Verify a tokenized asset's claims against the sponsor's own "
               "audited filings."),
]

_BY_ID = {p.id: p for p in _PEOPLE}
_DEPT_BY_ID = {d.id: d for d in _DEPARTMENTS}


# -------------------------------------------------------------------- lookups
def people() -> List[Person]:
    return list(_PEOPLE)


def departments() -> List[Department]:
    return list(_DEPARTMENTS)


def person(pid: str) -> Person:
    return _BY_ID[pid]


def department(did: str) -> Department:
    return _DEPT_BY_ID[did]


def officers() -> List[Person]:
    return [p for p in _PEOPLE if p.level is Level.OFFICER]


def managers() -> List[Person]:
    return [p for p in _PEOPLE if p.level is Level.MANAGER]


def role_of(pid: str) -> Level:
    return _BY_ID[pid].level


def manager_of(did: str) -> Optional[str]:
    d = _DEPT_BY_ID.get(did)
    return d.manager if d else None


def superior_of(pid: str) -> Optional[str]:
    return _BY_ID[pid].reports_to


def mechanisms_of(pid: str) -> tuple:
    return _BY_ID[pid].mechanisms


def chain_of_command(did: str) -> List[str]:
    """Everyone above a department, nearest first.

    Strict about its argument on purpose. This used to return `[]` for
    anything that was not a department, including a person id -- which made
    the segregation-of-duties test pass without testing anything, since
    `assert cio not in []` holds however the firm is wired. A silent empty
    answer to a wrong question is worse than an error.
    """
    if did not in _DEPT_BY_ID:
        raise KeyError(
            f"{did!r} is not a department. For a person, use chain_above()."
        )
    out: List[str] = []
    cur = manager_of(did)
    while cur:
        out.append(cur)
        cur = superior_of(cur)
    return out


def chain_above(pid: str) -> List[str]:
    """Everyone above a person, nearest first."""
    if pid not in _BY_ID:
        raise KeyError(f"{pid!r} is not a person on the chart")
    out: List[str] = []
    cur = superior_of(pid)
    while cur:
        out.append(cur)
        cur = superior_of(cur)
    return out


def departments_under(pid: str) -> List[str]:
    """Every department whose chain of command passes through this person."""
    return [d.id for d in _DEPARTMENTS if pid in chain_of_command(d.id)]


def holder_of(authority: Authority) -> str:
    for p in _PEOPLE:
        if authority in p.authorities:
            return p.id
    raise KeyError(f"nobody holds {authority}")


def escalates_to(dept_a: str, dept_b: str) -> str:
    """The lowest person who can settle a dispute between two departments.

    Escalation that always reaches the top is not escalation, it is a queue
    outside one person's door. A disagreement between two desks of the same
    officer should stop at that officer.
    """
    a = chain_of_command(dept_a)
    b = set(chain_of_command(dept_b))
    for pid in a:                  # nearest-first, so the first hit is lowest
        if pid in b:
            return pid
    raise KeyError(f"{dept_a} and {dept_b} share no superior")


def can_block(pid: str, did: str) -> bool:
    """The gate reaches everything, including desks that report elsewhere.

    A gate with a blind spot is not a gate, so this is deliberately not
    limited to the holder's own reporting line.
    """
    return (Authority.PUBLISH_GATE in _BY_ID[pid].authorities
            and did in _DEPT_BY_ID)


def can_allocate(pid: str, did: str) -> bool:
    return (Authority.ALLOCATION in _BY_ID[pid].authorities
            and did in _DEPT_BY_ID)


def reporting_lines() -> List[tuple]:
    """(subordinate, superior) pairs, for drawing the chart."""
    lines = [(p.id, p.reports_to) for p in _PEOPLE if p.reports_to]
    return lines + [(d.id, d.manager) for d in _DEPARTMENTS]
