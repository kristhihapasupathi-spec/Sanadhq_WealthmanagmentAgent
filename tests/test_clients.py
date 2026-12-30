"""The client file: a versioned policy, and a suitability record that survives.

The twelve IPS rules have worked for a long time, and until now they ran
against a `Profile` that existed for the length of one process and then
vanished. SANAD could evaluate suitability and could not evidence that it ever
had. In an advisory firm the investment policy statement *is* the file, and the
suitability record is the first thing a regulator asks to see.

Three properties are what make this a file rather than a cache, and each one is
a rule somebody is tempted to break under time pressure.

**A policy is never overwritten.** Changing a client's risk limit writes
version 2 and leaves version 1 exactly as it was. An IPS that can be edited in
place destroys the only evidence of what the advice was measured against, and
the question "was this suitable when it was given" then has no answer.

**A suitability record names the version it was judged against.** Without that
the record is an opinion with no standard attached. With it, a decision can be
reproduced years later against the policy that was actually in force.

**A record is never amended.** Re-running appends. A corrected record that
replaced the original would hide the thing worth knowing, which is that the
answer changed.

One guard is here for a legal reason rather than an engineering one. The store
refuses a client record that is not marked fictional. SANAD has not met the
obligations that UAE Federal Decree-Law No. 45 of 2021 places on anyone holding
real personal data, so the honest thing is for the code to refuse to hold any
-- not for a line in LEGAL.md to ask nicely.
"""

from datetime import date
from decimal import Decimal

import pytest

from sanad.agents.clients import (
    Client,
    ClientError,
    SqliteClientStore,
)
from sanad.calc.rules import Profile, run_rules
from sanad.skills import fixtures as fx


def _profile(**kw):
    base = fx.client()["profile"]
    fields = {f: getattr(base, f) for f in base.__dataclass_fields__}
    fields.update(kw)
    return Profile(**fields)


@pytest.fixture
def store():
    return SqliteClientStore(":memory:")


@pytest.fixture
def saved(store):
    store.add_client(Client(ref="FATIMA", classification="ordinary",
                            fictional=True))
    store.save_ips(_profile(), signed_off_on=date(2025, 10, 1))
    return store


# -------------------------------------------------------------- the client
def test_a_client_can_be_recorded_and_read_back(store):
    store.add_client(Client(ref="FATIMA", classification="ordinary",
                            fictional=True))
    assert [c.ref for c in store.clients()] == ["FATIMA"]
    assert store.client("FATIMA").classification == "ordinary"


def test_a_client_who_is_not_marked_fictional_is_refused(store):
    """The legal guard, enforced in code rather than requested in a document."""
    with pytest.raises(ClientError) as e:
        store.add_client(Client(ref="A REAL PERSON", classification="ordinary",
                                fictional=False))
    assert "45 of 2021" in str(e.value)
    assert store.clients() == []


def test_an_unknown_classification_is_refused(store):
    """Classification drives rule severity, so it cannot be a free string."""
    with pytest.raises(ClientError):
        store.add_client(Client(ref="X", classification="vip", fictional=True))


def test_the_same_client_cannot_be_added_twice(store):
    store.add_client(Client(ref="FATIMA", classification="ordinary",
                            fictional=True))
    with pytest.raises(ClientError):
        store.add_client(Client(ref="FATIMA", classification="professional",
                                fictional=True))


# ------------------------------------------------------- the versioned policy
def test_the_first_policy_saved_is_version_one(saved):
    assert saved.current_ips("FATIMA").version == 1


def test_changing_a_limit_writes_a_new_version(saved):
    saved.save_ips(_profile(max_stress_loss=Decimal("0.10")),
                   signed_off_on=date(2026, 4, 1))
    assert saved.current_ips("FATIMA").version == 2
    assert len(saved.ips_history("FATIMA")) == 2


def test_the_earlier_version_is_left_exactly_as_it_was(saved):
    """The property the whole design rests on: history is not editable."""
    saved.save_ips(_profile(max_stress_loss=Decimal("0.10")),
                   signed_off_on=date(2026, 4, 1))
    first = saved.ips_version("FATIMA", 1)
    assert first.profile.max_stress_loss == Decimal("0.15")
    assert first.signed_off_on == date(2025, 10, 1)


def test_a_policy_round_trips_through_the_store_unchanged(saved):
    """Every field, not just the ones a report happens to print."""
    original = _profile()
    stored = saved.current_ips("FATIMA").profile
    for name in original.__dataclass_fields__:
        assert getattr(stored, name) == getattr(original, name), name


def test_saving_an_identical_policy_does_not_create_a_version(saved):
    """A version that records no change is noise in the one place that must stay readable."""
    saved.save_ips(_profile(), signed_off_on=date(2025, 10, 1))
    assert len(saved.ips_history("FATIMA")) == 1


def test_a_policy_for_an_unknown_client_is_refused(store):
    with pytest.raises(ClientError):
        store.save_ips(_profile(client_ref="NOBODY"),
                       signed_off_on=date(2025, 10, 1))


# ---------------------------------------------------------- the review clock
def test_a_policy_past_its_review_interval_is_reported_as_due(saved):
    due = saved.due_for_review(as_at=date(2026, 11, 15))
    assert "FATIMA" in due


def test_a_policy_inside_its_review_interval_is_not_due(saved):
    assert saved.due_for_review(as_at=date(2026, 3, 1)) == []


# ------------------------------------------------------ the suitability record
def test_a_suitability_record_keeps_the_verdict_and_the_version(saved):
    f = fx.client()
    results = run_rules(f["profile"], fx.evidence_for(f))
    record = saved.record_suitability("FATIMA", results, as_at=date(2026, 9, 30))
    assert record.ips_version == 1
    assert record.breaches == sum(1 for r in results if r.breached)


def test_re_running_appends_rather_than_amending(saved):
    f = fx.client()
    results = run_rules(f["profile"], fx.evidence_for(f))
    saved.record_suitability("FATIMA", results, as_at=date(2026, 9, 30))
    saved.record_suitability("FATIMA", results, as_at=date(2026, 12, 31))
    assert len(saved.suitability_history("FATIMA")) == 2


def test_a_record_names_each_rule_that_failed(saved):
    f = fx.client()
    results = run_rules(f["profile"], fx.evidence_for(f))
    record = saved.record_suitability("FATIMA", results, as_at=date(2026, 9, 30))
    failed = [r.code for r in results if r.breached]
    assert failed, "the fixture client must breach something, or this proves nothing"
    for code in failed:
        assert code in record.failed_rules


def test_a_record_cannot_be_written_for_a_client_with_no_policy(store):
    store.add_client(Client(ref="NEW", classification="ordinary", fictional=True))
    with pytest.raises(ClientError) as e:
        store.record_suitability("NEW", [], as_at=date(2026, 9, 30))
    assert "policy" in str(e.value).lower()


def test_a_record_written_under_a_superseded_policy_is_flagged_stale(saved):
    """The question a review actually asks: what advice predates the current policy?

    A record is correct for the policy it was judged against and may be wrong
    for the one now in force. Nothing about the record changes -- it is the
    reading of it that does, so staleness is derived and never stored.
    """
    f = fx.client()
    results = run_rules(f["profile"], fx.evidence_for(f))
    saved.record_suitability("FATIMA", results, as_at=date(2026, 9, 30))
    assert saved.stale_records("FATIMA") == []

    saved.save_ips(_profile(max_stress_loss=Decimal("0.10")),
                   signed_off_on=date(2026, 11, 1))
    stale = saved.stale_records("FATIMA")
    assert len(stale) == 1
    assert stale[0].ips_version == 1


# ── firm separation ─────────────────────────────────────────────────────────
def _fictional(ref):
    return Client(ref=ref, classification="ordinary", fictional=True)


def test_a_firm_cannot_see_or_open_another_firms_client(tmp_path):
    db = tmp_path / "clients.db"
    a = SqliteClientStore(db, firm="firm-a")
    a.add_client(_fictional("A1"))
    b = SqliteClientStore(db, firm="firm-b")
    assert [c.ref for c in b.clients()] == []
    with pytest.raises(ClientError):
        b.client("A1")
    with pytest.raises(ClientError):
        b.ips_history("A1")
    with pytest.raises(ClientError):
        b.suitability_history("A1")
    assert [c.ref for c in a.clients()] == ["A1"]


def test_a_taken_reference_does_not_say_which_firm_holds_it(tmp_path):
    db = tmp_path / "clients.db"
    SqliteClientStore(db, firm="firm-a").add_client(_fictional("X"))
    with pytest.raises(ClientError) as e:
        SqliteClientStore(db, firm="firm-b").add_client(_fictional("X"))
    assert "firm-a" not in str(e.value)


def test_firm_id_is_validated():
    with pytest.raises(ClientError):
        SqliteClientStore(":memory:", firm="Firm A; DROP TABLE")


def test_a_store_from_before_firms_opens_as_the_demo_firm(tmp_path):
    import sqlite3
    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE clients (ref TEXT PRIMARY KEY, classification TEXT NOT NULL, "
                "fictional INTEGER NOT NULL, added_at TEXT NOT NULL)")
    con.execute("INSERT INTO clients VALUES ('OLD', 'ordinary', 1, '2026-01-01')")
    con.commit(); con.close()
    assert [c.ref for c in SqliteClientStore(db).clients()] == ["OLD"]
    assert SqliteClientStore(db, firm="other").clients() == []
