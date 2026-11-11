"""The office plan, checked as geometry rather than by looking at it.

A screenshot shows one camera angle. These checks cover the whole floor plate,
and they exist because the same class of bug was reported twice: rooms were
moved in the zone table while the walls were still described by a separate
hand-written list, so figures walked through walls and sat facing plaster.

The page now generates its walls and its walking routes from one zone table.
These tests read that table out of the page and re-derive the walls the same
way, so a future edit that reintroduces a second source of truth fails here
instead of in front of an audience.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pytest

from sanad import org

PAGE = Path(__file__).resolve().parents[1] / "office" / "SANAD-HQ.html"
DOOR_W = 2.6
PLATE = (-23.0, -16.0, 23.0, 16.0)
ROWDOOR = {
    1: dict(wall=-6.5, corr=-5.0, aisle=-7.4),
    2: dict(wall=-3.5, corr=-5.0, aisle=-2.6),
    3: dict(wall=9.0, corr=7.5, aisle=9.9),
}


# --------------------------------------------------------------- the plan
@pytest.fixture(scope="module")
def page() -> str:
    assert PAGE.exists(), f"the office page is missing: {PAGE}"
    return io.open(PAGE, encoding="utf-8").read()


@pytest.fixture(scope="module")
def zones(page: str) -> dict:
    blk = page[page.index("const Z = {"):]
    blk = blk[:blk.index("\n};")]
    Z = {}
    for m in re.finditer(
            r"(\w+):\s*\{x1:\s*(-?[\d.]+),\s*z1:\s*(-?[\d.]+),\s*x2:\s*(-?[\d.]+),"
            r"\s*z2:\s*(-?[\d.]+),\s*label:\s*'([^']*)',\s*floor:'(\w+)',"
            r"\s*row:(\d),\s*door:(-?[\d.]+),\s*kind:'(\w+)'", blk):
        Z[m.group(1)] = dict(
            x1=float(m.group(2)), z1=float(m.group(3)),
            x2=float(m.group(4)), z2=float(m.group(5)),
            label=m.group(6), row=int(m.group(8)),
            door=float(m.group(9)), kind=m.group(10))
    assert Z, "could not parse the zone table"
    return Z


@pytest.fixture(scope="module")
def seats(page: str) -> dict:
    blk = page[page.index("const SEATS = {"):]
    blk = blk[:blk.index("\n};")]
    return {
        m.group(1): [tuple(float(v) for v in p)
                     for p in re.findall(r"\[(-?[\d.]+),(-?[\d.]+)\]", m.group(2))]
        for m in re.finditer(r"(\w+):\s*\[(\[.*?\])\]\s*,", blk)
    }


@pytest.fixture(scope="module")
def walls(zones: dict) -> tuple:
    """Rebuild the walls the way the page generates them."""
    H, V = [], []

    def hwall(x1, x2, z, door=None):
        lo, hi = min(x1, x2), max(x1, x2)
        if door is None:
            H.append((lo, hi, z))
            return
        if door - DOOR_W / 2 > lo:
            H.append((lo, door - DOOR_W / 2, z))
        if door + DOOR_W / 2 < hi:
            H.append((door + DOOR_W / 2, hi, z))

    def rooms_in(r):
        return sorted([k for k in zones if zones[k]["row"] == r],
                      key=lambda k: zones[k]["x1"])

    hwall(PLATE[0], PLATE[2], PLATE[1])
    hwall(PLATE[0], PLATE[2], PLATE[3], door=3.0)
    V.append((PLATE[0], PLATE[1], PLATE[3]))
    V.append((PLATE[2], PLATE[1], PLATE[3]))

    for r in (1, 2, 3):
        ids = rooms_in(r)
        if not ids:
            continue
        rd = ROWDOOR[r]
        z1, z2 = zones[ids[0]]["z1"], zones[ids[0]]["z2"]
        for i in ids:
            hwall(zones[i]["x1"], zones[i]["x2"], rd["wall"], door=zones[i]["door"])
        far = z2 if rd["wall"] == z1 else z1
        if r == 2:
            for i in ids:
                d = zones[i]["door"] if zones[i]["kind"] == "cabin" else None
                hwall(zones[i]["x1"], zones[i]["x2"], far, door=d)
        for k in range(1, len(ids)):
            V.append((zones[ids[k]]["x1"], z1, z2))
    return H, V


def crossings(p, q, walls):
    """Every wall a straight move from p to q passes through."""
    H, V = walls
    (x1, z1), (x2, z2) = p, q
    hits = []
    if abs(z2 - z1) > 1e-9:
        for a, b, wz in H:
            if min(z1, z2) - 1e-9 < wz < max(z1, z2) + 1e-9:
                xc = x1 + (wz - z1) / (z2 - z1) * (x2 - x1)
                if a - 1e-9 <= xc <= b + 1e-9:
                    hits.append(f"wall z={wz} (x {a}..{b}) at x={xc:.2f}")
    if abs(x2 - x1) > 1e-9:
        for wx, a, b in V:
            if min(x1, x2) - 1e-9 < wx < max(x1, x2) + 1e-9:
                zc = z1 + (wx - x1) / (x2 - x1) * (z2 - z1)
                if a - 1e-9 <= zc <= b + 1e-9:
                    hits.append(f"partition x={wx} (z {a}..{b}) at z={zc:.2f}")
    return hits


# --------------------------------------------------------------- the checks
def test_every_department_on_the_org_chart_has_a_room(zones):
    missing = [d.id for d in org.departments() if d.id not in zones]
    assert not missing, f"no room for: {missing}"


def test_every_officer_has_an_office(zones):
    missing = [o.id for o in org.officers() if o.id not in zones]
    assert not missing, f"no office for: {missing}"


def test_no_room_overlaps_another(zones):
    ks = list(zones)
    for n, a in enumerate(ks):
        for b in ks[n + 1:]:
            ox = min(zones[a]["x2"], zones[b]["x2"]) - max(zones[a]["x1"], zones[b]["x1"])
            oz = min(zones[a]["z2"], zones[b]["z2"]) - max(zones[a]["z1"], zones[b]["z1"])
            assert not (ox > 0.01 and oz > 0.01), f"{a} overlaps {b}"


def test_no_room_escapes_the_floor_plate(zones):
    for k, z in zones.items():
        assert PLATE[0] <= z["x1"] < z["x2"] <= PLATE[2], f"{k} off plate in x"
        assert PLATE[1] <= z["z1"] < z["z2"] <= PLATE[3], f"{k} off plate in z"


def test_every_door_fits_the_wall_it_is_cut_into(zones):
    for k, z in zones.items():
        assert z["x1"] + DOOR_W / 2 <= z["door"] <= z["x2"] - DOOR_W / 2, (
            f"{k}: door at x={z['door']} does not fit {z['x1']}..{z['x2']}")


def test_nobody_walks_through_a_wall(zones, seats, walls):
    """Each agent's route to the Managing Director, against every wall."""
    md = zones["command"]
    table = (-7.5, -0.6)
    problems = []
    for rid, pts in seats.items():
        if rid == "command":
            continue
        z, rd = zones[rid], ROWDOOR[zones[rid]["row"]]
        seat = pts[0]
        path = [(seat[0], rd["aisle"]), (z["door"], rd["aisle"]), (z["door"], rd["corr"])]
        if z["row"] == 3:
            path += [(md["door"], ROWDOOR[3]["corr"]), (md["door"], md["z2"] - 0.9)]
        else:
            path += [(md["door"], ROWDOOR[2]["corr"]), (md["door"], ROWDOOR[2]["aisle"])]
        legs = [(seat[0], seat[1] + 0.55)] + path + [table]
        for a, b in zip(legs, legs[1:]):
            for hit in crossings(a, b, walls):
                problems.append(f"{rid} {a}->{b}: {hit}")
    assert not problems, "routes cross walls:\n  " + "\n  ".join(problems)


def test_every_seat_faces_a_screen_inside_its_own_room(zones, seats):
    """The desk sits 0.6 ahead of the seat and the monitor 1.0 beyond that.

    If the screen lands in or past the front wall, the agent is facing plaster.
    """
    problems = []
    for rid, pts in seats.items():
        z = zones[rid]
        for (sx, sz) in pts:
            if sz - 1.0 <= z["z1"] + 0.3:
                problems.append(f"{rid}: screen at z={sz - 1.0} is in the wall at {z['z1']}")
            if not (z["x1"] + 0.5 <= sx <= z["x2"] - 0.5):
                problems.append(f"{rid}: seat x={sx} outside {z['label']}")
            if sz + 0.55 >= z["z2"] - 0.4:
                problems.append(f"{rid}: figure at z={sz + 0.55} is inside the back wall")
    assert not problems, "seats facing a wall:\n  " + "\n  ".join(problems)


def test_no_figure_is_left_facing_a_random_direction(page):
    assert "Math.atan2(-(tx-x), -(tz-z))" in page, (
        "breakout figures are no longer aimed at a named table")
    assert "rnd(0,6.28); room.add(f)" not in page, (
        "a figure with a random facing angle has come back")


def test_the_cabin_guests_are_aimed_rather_than_hand_rotated(page):
    """Both guests in the Managing Director's cabin once sat facing outward.

    The cause was a hardcoded `x<0?Math.PI/2:-Math.PI/2` with the signs the
    wrong way round. Aiming them with atan2 at the thing they should look at
    is the only form that cannot be got backwards, so the hardcoded version
    must not come back.
    """
    assert "const faceTowards = (fx, fz, tx, tz) => Math.atan2(" in page, (
        "the cabin guests are no longer aimed at the table")
    assert "c.rotation.y = faceTowards(x, 0, 0, 0)" in page
    assert "g.rotation.y = faceTowards(x, 0, 0, 0)" in page
    assert "x<0?Math.PI/2:-Math.PI/2" not in page, (
        "the hand-rotated cabin guests are back, and they face the wall")


def test_a_figure_aimed_with_facetowards_really_does_face_its_target():
    """Check the convention itself, not just that the helper is called.

    rotation.y = t turns local forward (0,0,-1) into world (-sin t, -cos t).
    If that ever stops being true the aiming helper is silently wrong, and
    every figure in the building turns the wrong way at once.
    """
    import math

    def face(fx, fz, tx, tz):
        return math.atan2(-(tx - fx), -(tz - fz))

    for fx, fz, tx, tz in [(-2.1, 0, 0, 0), (2.1, 0, 0, 0),
                           (0, 3, 0, 0), (0, -3, 0, 0), (4, 4, 0, 0)]:
        t = face(fx, fz, tx, tz)
        forward = (-math.sin(t), -math.cos(t))
        to_target = (tx - fx, tz - fz)
        dot = forward[0] * to_target[0] + forward[1] * to_target[1]
        assert dot > 0, f"a figure at ({fx},{fz}) faces away from ({tx},{tz})"


def test_the_chief_investment_officer_has_the_largest_cabin(zones):
    cab = {k: (z["x2"] - z["x1"]) * (z["z2"] - z["z1"])
           for k, z in zones.items() if z["kind"] == "cabin"}
    assert cab, "no cabins in the plan"
    assert "cio" in cab
    for k, v in cab.items():
        if k != "cio":
            assert v < cab["cio"], f"{k} ({v}) is not smaller than the CIO ({cab['cio']})"


def test_labels_are_decluttered_rather_than_all_drawn_at_once(page):
    """The page must not go back to projecting every label at full opacity.

    This is the text-density regression guard: names collapse to a dot, and a
    single pass decides which labels survive each frame.
    """
    assert "function labelPass(w, h){" in page, "the declutter pass is gone"
    assert page.count("labelPass(w, h);") == 1, "the declutter pass is not called once"
    assert ".nameTag.mini .nm{display:none}" in page, "names no longer collapse"
    # the two naive loops this replaced
    assert "el.style.opacity = vis?1:0" not in page, "the old name-tag loop is back"
    assert "d.el.style.opacity = vis?0.95:0" not in page, "the old room-label loop is back"


def test_the_page_still_carries_the_company_name(page):
    assert "<title>SANAD HQ</title>" in page
    assert not re.search(r"\bFIN\b", page), "the old name survives on the page"


def test_the_headline_fact_count_matches_the_real_store(page):
    """The page's own number must come from the store, not from a literal.

    This was a hardcoded 4182 while the store held 1218, so the figure the
    page led with was the only number in the system that no page citation
    supported. On a system whose claim is that every figure traces to a cited
    page, that one is the most expensive to get wrong.
    """
    import sqlite3

    m = re.search(r"const FACTS_IN_STORE = (\d+);", page)
    assert m, "the page no longer stamps its fact count from the store"
    stamped = int(m.group(1))

    db = PAGE.parents[1] / "data" / "evidence" / "sanad.db"
    if not db.exists():                       # a clone without the evidence store
        pytest.skip(f"no evidence store at {db}")
    real = sqlite3.connect(str(db)).execute("select count(*) from facts").fetchone()[0]

    assert stamped == real, (
        f"the page says {stamped} facts, the store holds {real}. Re-stamp "
        f"FACTS_IN_STORE in office/SANAD-HQ.html."
    )


# ------------------------------------------------- furniture vs the doorways
def test_the_living_wall_leaves_the_committee_doorway_clear(page, zones):
    """A single 8.6m green panel once sat centred on this door.

    The wall tests only know about walls generated from the zone table, so a
    decorative panel parked across a doorway passed every one of them while
    the door opened into a hedge. This checks the decoration too.
    """
    m = re.search(r"const GREEN_PANELS = \[(.*?)\];", page)
    assert m, "the living wall is no longer declared as data a test can read"
    panels = [(float(a), float(b)) for a, b in
              re.findall(r"\[(-?[\d.]+),\s*(-?[\d.]+)\]", m.group(1))]
    assert panels, "no green panels parsed"

    door = zones["command"]["door"]
    lo, hi = door - DOOR_W / 2, door + DOOR_W / 2
    for cx, length in panels:
        a, b = cx - length / 2, cx + length / 2
        assert not (a < hi and b > lo), (
            f"a green panel spanning x {a}..{b} blocks the doorway at "
            f"x {lo}..{hi}")


def test_the_evidence_display_is_not_parked_in_the_doorway(page, zones):
    m = re.search(r"const SCREEN_X = (-?[\d.]+)", page)
    assert m, "the evidence display has no parseable position"
    sx = float(m.group(1))
    door = zones["command"]["door"]
    assert abs(sx - door) > DOOR_W, (
        f"the display at x={sx} stands in the doorway at x={door}")


def test_the_evidence_store_is_shown_on_a_wall_and_not_as_a_floating_orb(page):
    """It used to be a glowing icosahedron hovering over the meeting table."""
    assert "const SCREEN_X" in page, "the wall display is gone"
    assert "EVIDENCE STORE" in page, "the display lost its caption"
    assert "THE BRAIN" not in page, "the orb's caption is back"
    assert "brainRings" not in page, "the orb's rings are back"
    # the leaf geometry legitimately uses an icosahedron; the orb did not
    assert "IcosahedronGeometry(0.62" not in page, "the orb is back"


def test_the_committee_room_is_labelled_from_the_org_chart(page, zones):
    """The room takes its name from whoever holds the escalation authority.

    Tying the label to `org` rather than to a string in the page means a future
    change of that role cannot leave a retired job title painted on the floor,
    which is exactly what happened to "MANAGING DIRECTOR".
    """
    chair = org.person(org.holder_of(org.Authority.ESCALATION))
    assert "command" in zones, "the committee room is missing from the plan"
    assert zones["command"]["kind"] == "cabin"
    assert zones["command"]["label"] == chair.title.upper(), (
        f"the room says {zones['command']['label']!r} but the chart says "
        f"{chair.title.upper()!r}")
    assert "MANAGING DIRECTOR" not in page, "the room kept the retired title"
