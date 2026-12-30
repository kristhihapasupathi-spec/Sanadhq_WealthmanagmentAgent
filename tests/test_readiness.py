"""Demo lock, roles, the chained decision log and the personal-data guard."""

from __future__ import annotations

import importlib
import json

import pytest

from sanad import access, audit, config
from sanad.privacy import personal_data_in


# ── settings ────────────────────────────────────────────────────────────────
def test_settings_can_be_overridden_by_environment(monkeypatch):
    monkeypatch.setenv("SANAD_PAGE_CAP", "40")
    monkeypatch.setenv("SANAD_DEMO", "yes")
    monkeypatch.setenv("SANAD_APP_URL", "https://example.test/")
    c = importlib.reload(config)
    try:
        assert c.PAGE_CAP == 40 and c.DEMO is True and c.APP_URL == "https://example.test"
    finally:
        monkeypatch.delenv("SANAD_PAGE_CAP"); monkeypatch.delenv("SANAD_DEMO"); monkeypatch.delenv("SANAD_APP_URL")
        importlib.reload(config)


def test_a_bad_number_falls_back_to_the_default(monkeypatch):
    monkeypatch.setenv("SANAD_PAGE_CAP", "lots")
    try:
        assert importlib.reload(config).PAGE_CAP == 100
    finally:
        monkeypatch.delenv("SANAD_PAGE_CAP")
        importlib.reload(config)


def test_disclaimer_says_not_advice():
    assert "Not investment, tax or legal advice" in config.DISCLAIMER
    assert "never sent" in config.AI_DISCLOSURE


# ── roles ───────────────────────────────────────────────────────────────────
def test_every_approval_kind_has_a_rule():
    from ui.views.approvals import FILTERS
    for kind in filter(None, FILTERS.values()):
        assert kind in access.PERMISSIONS


@pytest.mark.parametrize("role,kind,ok", [
    (access.COMPLIANCE, "Evidence dispute", True),
    (access.ADVISER, "Evidence dispute", False),
    (access.OPERATOR, "Page spend", True),
    (access.ADVISER, "Page spend", False),
    (access.COMMITTEE, "Answer sign-off", True),
    (access.ADVISER, "Client breach list", True),
    (access.OPERATOR, "Client breach list", False),
])
def test_separation_of_duties(role, kind, ok):
    assert access.can_decide(role, kind, demo=False).allowed is ok


def test_unknown_role_or_kind_decides_nothing():
    assert not access.can_decide("Intern", "Page spend", demo=False).allowed
    assert not access.can_decide(access.OPERATOR, "Something new", demo=False).allowed


def test_demo_mode_locks_every_decision():
    v = access.can_decide(access.COMPLIANCE, "Evidence dispute", demo=True)
    assert not v.allowed and "demo" in v.reason


# ── audit log ───────────────────────────────────────────────────────────────
def test_chain_verifies_and_detects_an_edit(tmp_path):
    log = tmp_path / "d.jsonl"
    for n in range(3):
        audit.append(log, {"decision": f"d{n}", "role": access.COMPLIANCE})
    assert audit.verify(log) == audit.Check(True, 3, 0)
    lines = log.read_text(encoding="utf-8").splitlines()
    rec = json.loads(lines[1]); rec["decision"] = "changed"
    lines[1] = json.dumps(rec)
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    chk = audit.verify(log)
    assert not chk.ok and "line 2" in chk.problem


def test_chain_detects_a_deleted_record(tmp_path):
    log = tmp_path / "d.jsonl"
    for n in range(3):
        audit.append(log, {"decision": f"d{n}"})
    lines = log.read_text(encoding="utf-8").splitlines()
    log.write_text(lines[0] + "\n" + lines[2] + "\n", encoding="utf-8")
    assert not audit.verify(log).ok


def test_older_unchained_records_are_reported_not_failed(tmp_path):
    log = tmp_path / "d.jsonl"
    log.write_text(json.dumps({"decision": "old"}) + "\n", encoding="utf-8")
    audit.append(log, {"decision": "new"})
    assert audit.verify(log) == audit.Check(True, 1, 1)


def test_corrupt_line_fails_the_check(tmp_path):
    log = tmp_path / "d.jsonl"
    audit.append(log, {"decision": "a"})
    with log.open("a", encoding="utf-8") as fh:
        fh.write("{not json\n")
    assert not audit.verify(log).ok


# ── personal data ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("text,kind", [
    ("write to adviser@firm.ae", "an email address"),
    ("ID 784-1990-1234567-1", "an Emirates ID number"),
    ("call +971 50 123 4567", "a phone number"),
    ("AE07 0331 2345 6789 0123 456", "an IBAN"),
])
def test_personal_data_is_caught(text, kind):
    assert kind in personal_data_in(text)


def test_ordinary_notes_pass():
    assert personal_data_in("Takes 3 hours per review, uses Excel and the 2025 annual report") == []


def test_conversation_with_an_email_is_refused(tmp_path, monkeypatch):
    from ui import data
    monkeypatch.setattr(data, "INTERVIEWS", tmp_path / "i.jsonl")
    monkeypatch.setattr(data, "DEMO", False)
    assert not data.record_interview({"role": "RM", "process": "email me at a@b.co"})
    assert data.record_interview({"role": "RM", "process": "Two hours, by hand"})
    monkeypatch.setattr(data, "DEMO", True)
    assert not data.record_interview({"role": "RM", "process": "Two hours, by hand"})


def test_decision_refused_for_the_wrong_role(tmp_path, monkeypatch):
    from ui import data
    monkeypatch.setattr(data, "DECISIONS", tmp_path / "d.jsonl")
    monkeypatch.setattr(config, "DEMO", False)
    assert not data.record_decision({"role": access.ADVISER, "kind": "Page spend", "decision": "Approve"})
    assert data.record_decision({"role": access.OPERATOR, "kind": "Page spend", "decision": "Approve"})
    assert audit.verify(tmp_path / "d.jsonl").chained == 1


def test_client_profile_specialist_replaces_the_old_name():
    from sanad import org  # noqa: F401
    from ui.components import AGENT_COLOR
    assert "Client Profile Specialist" in AGENT_COLOR and "Client Interviewer" not in AGENT_COLOR
