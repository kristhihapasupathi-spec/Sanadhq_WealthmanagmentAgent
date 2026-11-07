"""The reporting structure, as a thing that can be checked.

Until now SANAD's hierarchy was implicit: nine agent roles, all of them
effectively answering to the Coordinator. That works at nine. It stops
working when two departments want the same page budget, or when one
department wants to publish something another department disputes.

An org layer must earn its place by making a decision nobody below it can
make. These tests encode the three rules that keep this structure honest,
because an org chart that is only a picture will drift from the code within a
week:

1. **Nobody bypasses their manager.** A department that reports straight to
   the top is a department with no accountable owner.
2. **The gate is independent of production.** The officer who wants output
   must not be the officer who approves output. If the Risk officer reported
   to the Investment officer, the veto would be worth nothing — which is the
   entire reason regulators require the separation.
3. **Every officer maps to a mechanism that already runs.** An officer whose
   authority is not backed by code is decoration, and decoration is how an
   org chart starts lying.
"""

import pytest

from sanad import org


# ───────────────────────────────────────────────── the shape of the structure
def test_every_department_has_exactly_one_manager():
    """Two managers is a turf war; none is nobody to ask."""
    for dept in org.departments():
        assert org.manager_of(dept.id) is not None, f"{dept.id} has no manager"


def test_every_manager_reports_to_an_officer():
    for m in org.managers():
        assert org.superior_of(m.id) is not None
        assert org.role_of(org.superior_of(m.id)) == org.Level.OFFICER


def test_no_department_bypasses_its_manager():
    """A dotted line to the top is how accountability goes missing."""
    for dept in org.departments():
        chain = org.chain_of_command(dept.id)
        assert org.Level.MANAGER in [org.role_of(p) for p in chain], (
            f"{dept.id} reaches the top without passing a manager: {chain}")


def test_the_chain_of_command_ends_at_one_person():
    tops = [p.id for p in org.people() if org.superior_of(p.id) is None]
    assert len(tops) == 1, f"expected a single head, found {tops}"


# ──────────────────────────────────────────── segregation of duties: the point
def test_the_gate_holder_does_not_report_to_the_production_officer():
    """The veto is worthless if the person vetoed signs the vetoer's reviews."""
    gate = org.holder_of(org.Authority.PUBLISH_GATE)
    production = org.holder_of(org.Authority.ALLOCATION)
    assert gate != production, "one officer holding both is no separation at all"
    assert production not in org.chain_of_command(gate), (
        "the gate holder reports through the officer whose work it blocks")


def test_the_gate_reaches_every_department():
    """A gate with a blind spot is not a gate."""
    gate = org.holder_of(org.Authority.PUBLISH_GATE)
    for dept in org.departments():
        assert org.can_block(gate, dept.id), f"{dept.id} is outside the gate"


def test_allocation_reaches_every_department():
    budget = org.holder_of(org.Authority.ALLOCATION)
    for dept in org.departments():
        assert org.can_allocate(budget, dept.id)


# ───────────────────────────────────────────────── disputes have one answer
def test_a_dispute_between_two_departments_escalates_to_one_named_person():
    a, b = "wealth", "tokenization"
    assert org.escalates_to(a, b) == org.escalates_to(b, a)
    assert org.role_of(org.escalates_to(a, b)) in (
        org.Level.OFFICER, org.Level.HEAD)


def test_two_departments_under_one_officer_do_not_escalate_to_the_top():
    """Escalation should stop at the lowest person who can actually decide."""
    decider = org.escalates_to("wealth", "tokenization")
    assert org.role_of(decider) == org.Level.OFFICER, (
        "a disagreement between two desks of one officer should not reach the head")


def test_a_dispute_across_officers_reaches_the_head():
    decider = org.escalates_to("wealth", "quality")
    assert org.role_of(decider) == org.Level.HEAD


# ──────────────────────────────────── an officer must correspond to real code
def test_every_officer_authority_names_a_mechanism_that_exists():
    """This is the test that stops the org chart becoming theatre."""
    import importlib
    for officer in org.officers():
        mechs = org.mechanisms_of(officer.id)
        assert mechs, f"{officer.title} has no mechanism — that is decoration"
        for dotted in mechs:
            module, _, attr = dotted.rpartition(".")
            mod = importlib.import_module(module)
            assert hasattr(mod, attr), f"{dotted} does not exist"


def test_no_officer_without_a_department_beneath_them():
    for officer in org.officers():
        assert org.departments_under(officer.id), (
            f"{officer.title} manages nobody")


# ───────────────────────────────────────────────────────── the two new desks
def test_wealth_and_tokenization_are_separate_departments():
    ids = {d.id for d in org.departments()}
    assert {"wealth", "tokenization"} <= ids


def test_wealth_and_tokenization_have_different_managers():
    assert org.manager_of("wealth") != org.manager_of("tokenization")


def test_both_new_managers_report_to_the_same_officer():
    """They are two desks of one book of business, so one officer owns both."""
    w = org.superior_of(org.manager_of("wealth"))
    t = org.superior_of(org.manager_of("tokenization"))
    assert w == t


def test_the_structure_is_no_deeper_than_four_levels():
    """Depth is latency and a place for facts to get corrupted. Cap it."""
    for dept in org.departments():
        assert len(org.chain_of_command(dept.id)) <= 3, (
            f"{dept.id} sits {len(org.chain_of_command(dept.id))} levels down")
