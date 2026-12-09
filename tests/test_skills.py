"""The registry must not be able to lie about what works."""

from decimal import Decimal

import pytest

from sanad.calc import rules
from sanad.skills import all_skills, by_team, coverage, get
from sanad.skills.registry import Blocker, Status
from sanad.skills.runner import run_all, run_skill, verify


# --------------------------------------------------------- registry integrity

def test_all_ninety_two_skills_are_registered():
    """A tripwire, not a target. If this number moves, it moved on purpose.

    It moved on purpose, twice. Four skills came with the bank capital path:
    three for the capital arithmetic and one for the router that chooses
    between questions. Three more came with the client file: the policy's own
    version history, the suitability record, and the review clock. The number
    is written out in the test name as well as the assertion so that growing
    the registry costs an edit here and cannot happen quietly.
    """
    assert len(all_skills()) == 92


def test_every_skill_is_either_implemented_or_has_a_blocker():
    for s in all_skills():
        assert (s.run is None) != (s.blocker is None), f"{s.id}: must be one or the other"


def test_no_duplicate_ids():
    ids = [s.id for s in all_skills()]
    assert len(ids) == len(set(ids))


def test_every_skill_names_what_it_replaces():
    for s in all_skills():
        assert s.replaces and len(s.replaces) > 8, f"{s.id}: weak 'replaces' text"


def test_every_skill_belongs_to_a_department_on_the_org_chart():
    """The registry and the reporting structure must describe one firm.

    Tying this to `sanad.org` rather than a hardcoded list means a department
    cannot be added to the chart without skills, or skills added to a
    department nobody manages. `command` is the exception on purpose: it is
    the Managing Director's own desk, not a department with staff.
    """
    from sanad import org
    teams = set(by_team())
    chart = {d.id for d in org.departments()} | {"command"}
    assert teams == chart, f"registry {teams ^ chart} is not on the org chart"


def test_priorities_are_valid():
    for s in all_skills():
        assert s.priority in ("M", "S", "L")


# ------------------------------------------------- the claim must match reality

def test_every_skill_claiming_to_work_actually_executes():
    """The whole point of the registry: status is derived, never asserted."""
    report = verify()
    assert report["failures"] == [], f"skills that claim to work but raise: {report['failures']}"
    assert report["claimed_working"] == report["actually_ran"]


def test_blocked_skills_report_a_reason_not_a_crash():
    for s in all_skills():
        if s.status is Status.BLOCKED:
            r = run_skill(s.id)
            assert r.blocked, f"{s.id} should report a blocker"
            assert not r.error, f"{s.id} should not raise when blocked"


def test_coverage_numbers_are_derived_from_the_registry():
    c = coverage()
    assert c["defined"] == 92
    assert c["working"] == sum(1 for s in all_skills() if s.status is Status.WORKING)
    assert c["working"] + sum(c["blockers"].values()) == 92
    # per-team figures must add back up to the total
    assert sum(t["defined"] for t in c["teams"].values()) == 92
    assert sum(t["working"] for t in c["teams"].values()) == c["working"]


def test_signature_skills_are_counted():
    c = coverage()
    assert c["signature"] == 22
    assert c["signature_working"] <= c["signature"]


# -------------------------------------------------- the signature skills work

@pytest.mark.parametrize("skill_id", [
    "maturity-wall", "rate-stress-test", "portfolio-debt-wall",
    "ifrs16-consistency-check", "sharia-multi-method",
    "fund-look-through", "hidden-concentration-check", "income-ladder-match",
])
def test_signature_skill_runs(skill_id):
    s = get(skill_id)
    assert s.signature, f"{skill_id} should be marked signature"
    r = run_skill(skill_id)
    assert r.ok, f"{skill_id} failed: {r.error}"
    assert r.value is not None


def test_portfolio_debt_wall_produces_a_real_exposure():
    r = run_skill("portfolio-debt-wall")
    assert r.ok
    assert r.value.exposure_24m > 0
    assert r.value.coverage is not None


def test_hidden_concentration_finds_the_overlap():
    r = run_skill("hidden-concentration-check")
    assert r.ok
    issuers = [b.issuer for b in r.value]
    assert "DEV_A" in issuers            # held directly and inside the ETF
    assert any(b.hidden for b in r.value)


def test_ifrs16_check_blocks_the_mixed_pairing():
    r = run_skill("ifrs16-consistency-check")
    assert r.ok
    assert r.value["mixed_pairing"] == "blocked"


def test_sharia_screen_shows_methods_disagreeing():
    r = run_skill("sharia-multi-method")
    assert r.ok
    assert len(r.value.results) == 6     # three methodologies, with and without leases


# ---------------------------------------------------------- the rule engine

def test_ips_monitor_returns_a_status_for_every_rule():
    r = run_skill("ips-monitor")
    assert r.ok
    assert len(r.value) == 12
    codes = [x.code for x in r.value]
    assert codes == [f"R{i}" for i in range(1, 13)]


def test_rules_with_missing_inputs_are_unknown_not_green():
    profile = rules.Profile(client_ref="EMPTY")
    results = rules.run_rules(profile, {})
    assert all(x.status in (rules.Status.UNKNOWN, rules.Status.INFO) for x in results)
    assert not any(x.status is rules.Status.GREEN for x in results)


def test_concentration_rule_goes_red_on_a_hidden_breach():
    r = run_skill("ips-monitor")
    r4 = [x for x in r.value if x.code == "R4"][0]
    assert r4.status is rules.Status.RED
    assert "hidden" in r4.detail.lower()


def test_rule_setup_reports_which_rules_cannot_be_tested_yet():
    r = run_skill("rule-setup")
    assert r.ok
    assert r.value["rules_defined"] == 12
    assert r.value["testable_now"] < 12          # some inputs need licensed data
    assert r.value["untestable"]


# ------------------------------------------------------------ blockers map

def test_blockers_point_at_real_dependencies():
    counts = coverage()["blockers"]
    assert set(counts) <= {b.name for b in Blocker}
    # the biggest blockers should be the honest ones: filings and the model
    assert counts.get("NEEDS_LLM", 0) >= 10
    assert counts.get("NEEDS_STORE", 0) <= 2  # the forecast log was the big one; it is built


def test_no_skill_is_blocked_as_not_started_without_a_note_or_plan():
    # NOT_STARTED is allowed but should be rare — it means we simply have not built it.
    not_started = [s.id for s in all_skills() if s.blocker is Blocker.NOT_STARTED]
    assert len(not_started) <= 6, f"too many unexplained gaps: {not_started}"
