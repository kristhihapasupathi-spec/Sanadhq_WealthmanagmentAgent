"""The client file: a versioned policy, and a suitability record that survives.

The twelve IPS rules in `sanad.calc.rules` have worked for a long time, and
until now they ran against a `Profile` that lived for the length of one process
and then vanished. So SANAD could evaluate suitability and could not evidence
that it ever had, which is the wrong half of the job: in an advisory firm the
investment policy statement *is* the file, and the suitability record is the
first thing a regulator asks to see.

Three properties make this a file rather than a cache, and each is a rule
somebody is tempted to break when a client wants a limit changed today.

**A policy is never overwritten.** Changing a limit writes a new version and
leaves the old one exactly as it was. An IPS edited in place destroys the only
evidence of what the advice was measured against, and "was this suitable when
it was given" then has no answer at all.

**A record names the version it was judged against.** Without that it is an
opinion with no standard attached. With it, a decision made two years ago can
be reproduced against the policy that was actually in force.

**A record is never amended.** Re-running appends. Replacing a record would
hide the one thing worth knowing, which is that the answer changed.

Staleness is derived rather than stored, for the same reason. A record stays
correct for the policy it was judged against; what changes when a new version
is signed is the *reading* of it, so `stale_records` computes that on demand
and nothing is written back over history.

One guard here is legal rather than technical. The store refuses a client who
is not marked fictional. SANAD has not met the obligations that UAE Federal
Decree-Law No. 45 of 2021 places on anyone holding real personal data, and the
honest response is for the code to refuse to hold any -- not for a paragraph in
LEGAL.md to ask politely while the table accepts whatever it is given.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from sanad.calc.rules import Profile, RuleResult, summarise

# The client categories that change what advice is permitted. Held as a closed
# set because classification drives rule severity, and a free string meant a
# typo silently became a category with no rules attached to it.
CLASSIFICATIONS = ("ordinary", "professional", "market-counterparty")

# Which fields need converting on the way in and out of JSON. Listed rather
# than sniffed, so a field added to `Profile` fails the round-trip test loudly
# instead of being quietly stored as its repr.
_DECIMALS = ("max_stress_loss", "single_issuer_limit", "sector_limit",
             "refinancing_limit", "required_return", "emergency_reserve",
             "sharia_warning_margin")
_DATES = ("signed_off_on",)
_SETS = ("permitted_instruments",)
_PAIRS = ("planned_outflows",)


class ClientError(ValueError):
    """Raised when a client record would be wrong, or must not be held at all."""


@dataclass(frozen=True)
class Client:
    ref: str
    classification: str = "ordinary"
    fictional: bool = False
    added_at: str = ""


@dataclass(frozen=True)
class IpsVersion:
    """One signed-off policy. Immutable once written."""

    client_ref: str
    version: int
    signed_off_on: Optional[date]
    profile: Profile
    saved_at: str


@dataclass(frozen=True)
class SuitabilityRecord:
    """One run of the rules, against one named policy version."""

    client_ref: str
    ips_version: int
    as_at: date
    run_at: str
    breaches: int
    failed_rules: Sequence[str]
    summary: Dict[str, int]


# --------------------------------------------------------------- serialising
def _encode(profile: Profile) -> str:
    out: Dict[str, Any] = {}
    for name in profile.__dataclass_fields__:
        value = getattr(profile, name)
        if name in _DECIMALS:
            out[name] = None if value is None else str(value)
        elif name in _DATES:
            out[name] = None if value is None else value.isoformat()
        elif name in _SETS:
            out[name] = sorted(value)
        elif name in _PAIRS:
            out[name] = [[d.isoformat(), str(amount)] for d, amount in value]
        else:
            out[name] = value
    return json.dumps(out, sort_keys=True)


def _decode(payload: str) -> Profile:
    raw = json.loads(payload)
    fields: Dict[str, Any] = {}
    for name, value in raw.items():
        if name in _DECIMALS:
            fields[name] = None if value is None else Decimal(value)
        elif name in _DATES:
            fields[name] = None if value is None else date.fromisoformat(value)
        elif name in _SETS:
            fields[name] = set(value)
        elif name in _PAIRS:
            # Tuples, not lists: a `Profile` rebuilt with lists is not equal to
            # the one that was saved, and a round trip that changes the object
            # is not a round trip.
            fields[name] = [(date.fromisoformat(d), Decimal(a)) for d, a in value]
        else:
            fields[name] = value
    return Profile(**fields)


def _plus_months(start: date, months: int) -> date:
    """`start` advanced by whole months, clamped to the month's last day."""
    total = (start.year * 12 + start.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    day = start.day
    while day > 1:
        try:
            return date(year, month, day)
        except ValueError:
            day -= 1
    return date(year, month, 1)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------ the store
class SqliteClientStore:
    """Clients, their policy history, and every suitability run against it."""

    def __init__(self, path: str | Path = ":memory:", firm: str = "demo") -> None:
        # One store serves one firm at a time: every read is scoped to `firm`, so a
        # second firm's adviser cannot list, open or judge the first firm's clients.
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", firm or ""):
            raise ClientError(f"{firm!r} is not a valid firm id (lower-case letters, digits and hyphens)")
        self.firm = firm
        self._db = sqlite3.connect(str(path), timeout=10)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA busy_timeout = 10000")
        self._db.execute("PRAGMA synchronous = FULL")
        self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS clients (
                ref TEXT PRIMARY KEY,
                classification TEXT NOT NULL,
                fictional INTEGER NOT NULL,
                added_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ips (
                client_ref TEXT NOT NULL,
                version INTEGER NOT NULL,
                signed_off_on TEXT,
                payload TEXT NOT NULL,
                saved_at TEXT NOT NULL,
                PRIMARY KEY (client_ref, version)
            );
            CREATE TABLE IF NOT EXISTS suitability (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_ref TEXT NOT NULL,
                ips_version INTEGER NOT NULL,
                as_at TEXT NOT NULL,
                run_at TEXT NOT NULL,
                breaches INTEGER NOT NULL,
                failed_rules TEXT NOT NULL,
                summary TEXT NOT NULL
            );
            """
        )
        # Stores written before firms existed belong to the demo firm.
        cols = {r["name"] for r in self._db.execute("PRAGMA table_info(clients)")}
        if "firm" not in cols:
            self._db.execute("ALTER TABLE clients ADD COLUMN firm TEXT NOT NULL DEFAULT 'demo'")
        self._db.commit()

    # -- clients -----------------------------------------------------------
    def add_client(self, client: Client) -> Client:
        if not client.fictional:
            raise ClientError(
                f"refusing to store {client.ref!r}: a client record is only "
                f"accepted when it is marked fictional. SANAD has not met the "
                f"obligations UAE Federal Decree-Law No. 45 of 2021 places on "
                f"anyone holding real personal data, so it holds none. See "
                f"LEGAL.md."
            )
        if client.classification not in CLASSIFICATIONS:
            raise ClientError(
                f"{client.classification!r} is not a client classification. "
                f"Choose one of {', '.join(CLASSIFICATIONS)} -- the "
                f"classification decides what advice is permitted and will not "
                f"be invented."
            )
        if self._db.execute("SELECT 1 FROM clients WHERE ref = ?",
                            (client.ref,)).fetchone():
            # The same words whichever firm holds it: the reply must not reveal another firm's client.
            raise ClientError(
                f"{client.ref!r} cannot be added: that reference is in use. To "
                f"change a classification, record the change rather than "
                f"replacing the client."
            )
        self._db.execute(
            "INSERT INTO clients (ref, classification, fictional, added_at, firm) "
            "VALUES (?,?,?,?,?)",
            (client.ref, client.classification, 1, _now(), self.firm),
        )
        self._db.commit()
        return client

    def clients(self) -> List[Client]:
        return [
            Client(ref=r["ref"], classification=r["classification"],
                   fictional=bool(r["fictional"]), added_at=r["added_at"])
            for r in self._db.execute("SELECT * FROM clients WHERE firm = ? ORDER BY ref", (self.firm,))
        ]

    def client(self, ref: str) -> Client:
        row = self._db.execute("SELECT * FROM clients WHERE ref = ? AND firm = ?",
                               (ref, self.firm)).fetchone()
        if row is None:
            raise ClientError(f"{ref!r} is not a client on file")
        return Client(ref=row["ref"], classification=row["classification"],
                      fictional=bool(row["fictional"]), added_at=row["added_at"])

    # -- the policy --------------------------------------------------------
    def save_ips(self, profile: Profile,
                 signed_off_on: Optional[date] = None) -> IpsVersion:
        """Record a policy. A changed policy becomes a new version; history stays.

        An identical policy does not create a version. A version recording no
        change is noise in the one table that has to stay readable years later.
        """
        self.client(profile.client_ref)          # raises if unknown
        if signed_off_on is not None:
            profile = replace(profile, signed_off_on=signed_off_on)
        payload = _encode(profile)

        current = self.current_ips(profile.client_ref, missing_ok=True)
        if current is not None and _encode(current.profile) == payload:
            return current

        version = (current.version + 1) if current else 1
        saved_at = _now()
        self._db.execute(
            "INSERT INTO ips (client_ref, version, signed_off_on, payload, "
            "saved_at) VALUES (?,?,?,?,?)",
            (profile.client_ref, version,
             profile.signed_off_on.isoformat() if profile.signed_off_on else None,
             payload, saved_at),
        )
        self._db.commit()
        return IpsVersion(client_ref=profile.client_ref, version=version,
                          signed_off_on=profile.signed_off_on, profile=profile,
                          saved_at=saved_at)

    @staticmethod
    def _ips(row: sqlite3.Row) -> IpsVersion:
        return IpsVersion(
            client_ref=row["client_ref"], version=row["version"],
            signed_off_on=(date.fromisoformat(row["signed_off_on"])
                           if row["signed_off_on"] else None),
            profile=_decode(row["payload"]), saved_at=row["saved_at"],
        )

    def ips_history(self, ref: str) -> List[IpsVersion]:
        self.client(ref)                         # scoped to this firm; raises otherwise
        return [self._ips(r) for r in self._db.execute(
            "SELECT * FROM ips WHERE client_ref = ? ORDER BY version", (ref,))]

    def ips_version(self, ref: str, version: int) -> IpsVersion:
        self.client(ref)
        row = self._db.execute(
            "SELECT * FROM ips WHERE client_ref = ? AND version = ?",
            (ref, version)).fetchone()
        if row is None:
            raise ClientError(f"{ref!r} has no policy version {version}")
        return self._ips(row)

    def current_ips(self, ref: str, missing_ok: bool = False
                    ) -> Optional[IpsVersion]:
        self.client(ref)
        row = self._db.execute(
            "SELECT * FROM ips WHERE client_ref = ? ORDER BY version DESC "
            "LIMIT 1", (ref,)).fetchone()
        if row is None:
            if missing_ok:
                return None
            raise ClientError(
                f"{ref!r} has no investment policy on file. Nothing can be "
                f"judged suitable against a policy that does not exist."
            )
        return self._ips(row)

    def due_for_review(self, as_at: date) -> List[str]:
        """Clients whose current policy has passed its own review interval."""
        due = []
        for client in self.clients():
            ips = self.current_ips(client.ref, missing_ok=True)
            if ips is None or ips.signed_off_on is None:
                continue
            if _plus_months(ips.signed_off_on, ips.profile.review_months) <= as_at:
                due.append(client.ref)
        return due

    # -- the suitability record -------------------------------------------
    def record_suitability(self, ref: str, results: Sequence[RuleResult],
                           as_at: date) -> SuitabilityRecord:
        """Append one run of the rules, naming the policy version it used."""
        ips = self.current_ips(ref)              # raises if there is no policy
        failed = [r.code for r in results if r.breached]
        record = SuitabilityRecord(
            client_ref=ref, ips_version=ips.version, as_at=as_at,
            run_at=_now(), breaches=len(failed), failed_rules=tuple(failed),
            summary=summarise(list(results)),
        )
        self._db.execute(
            "INSERT INTO suitability (client_ref, ips_version, as_at, run_at, "
            "breaches, failed_rules, summary) VALUES (?,?,?,?,?,?,?)",
            (ref, ips.version, as_at.isoformat(), record.run_at,
             record.breaches, json.dumps(list(failed)),
             json.dumps(record.summary, sort_keys=True)),
        )
        self._db.commit()
        return record

    def suitability_history(self, ref: str) -> List[SuitabilityRecord]:
        self.client(ref)
        return [
            SuitabilityRecord(
                client_ref=r["client_ref"], ips_version=r["ips_version"],
                as_at=date.fromisoformat(r["as_at"]), run_at=r["run_at"],
                breaches=r["breaches"],
                failed_rules=tuple(json.loads(r["failed_rules"])),
                summary=json.loads(r["summary"]),
            )
            for r in self._db.execute(
                "SELECT * FROM suitability WHERE client_ref = ? "
                "ORDER BY id", (ref,))
        ]

    def stale_records(self, ref: str) -> List[SuitabilityRecord]:
        """Runs judged against a policy that is no longer the current one.

        Derived, never stored. The record is still correct for the policy it
        used; it is the reading of it that changed when a new version was
        signed, and writing staleness back would edit history to say something
        it did not say at the time.
        """
        current = self.current_ips(ref, missing_ok=True)
        if current is None:
            return []
        return [r for r in self.suitability_history(ref)
                if r.ips_version < current.version]
