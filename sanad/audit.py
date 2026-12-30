"""An append-only decision log that shows when it has been edited.

Each record carries the SHA-256 of the record before it (`prev`) and of itself
(`hash`), so changing, deleting or reordering any earlier line breaks every
hash after it. That does not stop someone with the file from rewriting it end
to end; it makes a quiet edit of one decision visible, which is what an audit
log is for. Records written before chaining was added are reported as
unchained rather than failed.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

GENESIS = "0" * 64


def _digest(rec: dict) -> str:
    body = {k: v for k, v in rec.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _lines(path: Path) -> List[dict]:
    if not path.exists():
        return []
    out = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            out.append(json.loads(raw))
        except json.JSONDecodeError:
            out.append({"_corrupt": raw})
    return out


def append(path: Path, rec: dict, now: Optional[str] = None) -> dict:
    """Write one record, chained to the last. Raises OSError if it cannot be written."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    prior = [r for r in _lines(path) if "hash" in r]
    rec = dict(rec, at=now or datetime.now(timezone.utc).isoformat(timespec="seconds"),
               prev=prior[-1]["hash"] if prior else GENESIS)
    rec["hash"] = _digest(rec)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    return rec


@dataclass(frozen=True)
class Check:
    ok: bool
    chained: int
    unchained: int
    problem: str = ""


def verify(path: Path) -> Check:
    """Re-walk the chain. `ok` is False at the first record that does not fit."""
    prev, chained, unchained = GENESIS, 0, 0
    for n, rec in enumerate(_lines(Path(path)), 1):
        if "_corrupt" in rec:
            return Check(False, chained, unchained, f"line {n} is not valid JSON")
        if "hash" not in rec:
            if chained:
                return Check(False, chained, unchained, f"line {n} has no hash after the chain began")
            unchained += 1
            continue
        if rec.get("prev") != prev:
            return Check(False, chained, unchained, f"line {n} does not follow the record before it")
        if _digest(rec) != rec["hash"]:
            return Check(False, chained, unchained, f"line {n} was changed after it was written")
        prev, chained = rec["hash"], chained + 1
    return Check(True, chained, unchained)
