"""The office screen says only what the evidence store supports.

The page opens with no server, so it carries a copy of SANAD's results. A copy
drifts. These tests rebuild the results and compare, and they hold the line on
the fault this replaced: an invented profit figure attributed to a real,
listed company, on a system whose whole claim is that nothing is invented.
"""

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from sanad import office
from sanad.agents import weakest
from sanad.agents.analyst import Citation
from sanad.calc.bank import BankError, break_point

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "office" / "SANAD-HQ.html"


@pytest.fixture(scope="module")
def page():
    return PAGE.read_text(encoding="utf-8")


@pytest.fixture()
def data(page):
    return office.read_stamp(page)


def cite(doc="x-annual-report.pdf", page=1, key="k"):
    return Citation(key, Decimal(1), "AED_MN", "AT-2025-12-31", doc, page, "q")


# ------------------------------------------------------------- the break point
def test_the_break_point_lands_exactly_on_the_floor():
    b = break_point(Decimal("16"), Decimal("12.8"))
    assert b.rwa_growth_pct == Decimal("25.0")       # 16 / 1.25 = 12.8
    assert b.capital_fall_pct == Decimal("20.0")     # 16 * 0.80 = 12.8


def test_a_ratio_at_or_under_its_floor_has_no_room_to_report():
    for ratio in ("12.8", "12"):
        with pytest.raises(BankError):
            break_point(Decimal(ratio), Decimal("12.8"))


# ------------------------------------------------------------ the weakest link
def test_a_choice_that_changes_the_number_is_named_first():
    view = SimpleNamespace(inputs=[cite("x-presentation.pdf")], period="AT-2025-12-31",
                           spread=(Decimal("0.4"), Decimal("0.9")),
                           passed_over=["AT-2026-09-30"])
    assert [w.kind for w in weakest.find(view).weaknesses] == [
        "choice", "not-current", "standing", "one-page"]


def test_audited_figures_from_several_pages_have_no_weakness_of_these_kinds():
    view = SimpleNamespace(inputs=[cite(page=1), cite(page=2)])
    assert weakest.find(view).first is None


def test_no_break_point_is_invented_where_no_limit_was_read():
    link = weakest.find(SimpleNamespace(inputs=[cite()]))
    assert not link.has_limit and "No limit" in link.break_text


# ---------------------------------------------------------------- the page data
def test_the_page_carries_what_the_store_supports_today(data):
    if not (ROOT / "data/evidence/sanad.db").exists():
        pytest.skip("no evidence store in this clone")
    from sanad.cli import office_payload
    fresh = office_payload()
    fresh.pop("built")
    data.pop("built")
    assert data == fresh, "run `python -m sanad.cli office` to refresh the page"


def test_every_answer_can_be_checked_by_hand(data):
    assert data["companies"]
    for c in data["companies"]:
        for a in c["answers"]:
            assert a["inputs"], a["id"]
            for i in a["inputs"]:
                assert i["quote"] and i["page"] and i["doc"]
                assert i["href"].endswith(f"#page={i['page']}")


def test_no_invented_finding_about_a_real_company_survives(page):
    assert "Net profit up 22%" not in page
    assert "Union Properties" not in page
    assert "Math.random()*4" not in page, "the running-agents count was a random number"


def test_the_client_is_fictional_and_judged_by_a_policy_already_signed(data):
    assert data["client"]["fictional"] is True
    review = next(r for r in data["client"]["rules"] if r["code"] == "R9")
    assert "-" not in review["detail"], "tested against a policy signed later"


def test_stamping_changes_only_the_data_block():
    html = f"<a>{office.START}\nconst SANAD = {{}};\n{office.END}<b>"
    out = office.stamp(html, {"x": "</script>"})
    assert out.startswith("<a>") and out.endswith("<b>")
    assert "</script>" not in out and office.read_stamp(out) == {"x": "</script>"}


# ---------------------------------------------------------------- the charts
def _charts(data):
    return [ch for c in data["companies"] for a in c["answers"] for ch in a["charts"]] \
        + data["client"]["charts"]


def test_every_bar_is_as_long_as_the_number_printed_beside_it(data):
    """A bar and its label come from one figure, so neither can drift."""
    say = lambda s: float(s.rstrip("%x").replace(",", ""))
    assert _charts(data)
    for ch in _charts(data):
        pieces = ch.get("parts") or [p for r in ch["rows"] for p in r.get("parts", [r])]
        for p in pieces:
            assert say(p["say"]) == pytest.approx(p["value"]), (ch["title"], p)
        for r in ch.get("rows", []):
            if r.get("mark"):
                assert say(r["mark"]["say"]) == pytest.approx(r["mark"]["value"])


def test_the_pieces_of_a_whole_add_up_to_it(data):
    for ch in _charts(data):
        if ch["kind"] == "parts":
            assert sum(p["value"] for p in ch["parts"]) == pytest.approx(100, abs=0.2), ch["title"]
        if ch["kind"] == "steps":
            first, *moves, last = ch["rows"]
            assert first["value"] + sum(m["value"] for m in moves) == pytest.approx(last["value"], abs=0.011)


def test_the_client_charts_agree_with_the_rules_beside_them(data):
    rules = {r["code"]: r for r in data["client"]["rules"]}
    charts = {c["title"]: c for c in data["client"]["charts"]}
    issuers = next(c for t, c in charts.items() if t.startswith("Exposure"))["rows"]
    over = [r for r in issuers if sum(p["value"] for p in r["parts"]) > r["mark"]["value"]]
    assert over and all(f"{r['label']} {r['total']}" in rules["R4"]["detail"] for r in over)
    refi = next(c for t, c in charts.items() if t.startswith("Debt that"))["rows"][0]
    assert refi["total"] in rules["R5"]["detail"] and refi["mark"]["say"] in rules["R5"]["detail"]


def test_the_test_cases_are_labelled_and_pass(data):
    """Agents with no real run yet are shown on their skill's own test inputs, said to be so."""
    assert set(data["cases"]) >= {"token-disclosure-check", "token-fee-stack", "token-suitability-check", "bank-valuation"}
    for name, case in data["cases"].items():
        assert case["ok"], name
        live = "from live runs" in str((case["value"] or {}).get("evidence", ""))
        assert case["testInputs"] is (not live), name
