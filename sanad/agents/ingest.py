"""Moving a run's output into the durable store.

A JSON file of facts is the record of one run. The store is where facts from
every run live together -- and it is the only place a disagreement between two
documents can surface at all, because a conflict needs both sides present.

The load re-verifies every citation against the PDF rather than trusting the
file. This system wrote the file, but a file on disk can be edited by anything,
and a fact that cannot be traced to a page must not enter the store merely
because it arrived in a familiar format. The page is the authority.

Page text is fetched once per document, not once per fact: re-extracting a
258-page annual report for each of four hundred facts would take minutes and
produce identical text every time.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Union

from sanad.agents.evidence import CitationError, Fact

REQUIRED = ("key", "value", "unit", "period", "doc", "page", "quote")


@dataclass
class Loaded:
    """What a load did, and what it would not accept."""

    source: str
    stored: int = 0
    already_held: int = 0
    refused: List[str] = field(default_factory=list)

    @property
    def read(self) -> int:
        return self.stored + self.already_held + len(self.refused)


def _fact_from(record: Mapping) -> Fact:
    missing = [f for f in REQUIRED if f not in record]
    if missing:
        raise ValueError(f"record is missing {', '.join(missing)}")
    try:
        value = Decimal(str(record["value"]))
    except InvalidOperation as e:
        raise ValueError(f"value {record['value']!r} is not a number") from e
    return Fact(
        key=str(record["key"]),
        value=value,
        unit=str(record["unit"]),
        period=str(record["period"]),
        doc=str(record["doc"]),
        page=int(record["page"]),
        quote=str(record["quote"]),
        agent=str(record.get("agent", "filings-reader")),
        note=str(record.get("note", "")),
        subject=str(record.get("subject", "")),
    )


def load_evidence(
    path: Union[str, Path],
    store,
    pages_for: Callable[[str], Mapping[int, str]],
    subject_for: Optional[Callable[[str], str]] = None,
) -> Loaded:
    """Load a run's facts into `store`, re-checking every citation.

    `pages_for` maps a document name to its page text. It is injected so the
    load can be tested without a PDF, and so the caller decides where the
    filings live.

    `subject_for` names the company a document belongs to, for records written
    before the store knew about companies. A record that already names its
    subject is never overridden -- the file is closer to the filing than the
    folder layout is.
    """
    path = Path(path)
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError(
            f"{path.name} should hold a list of facts, found "
            f"{type(records).__name__}"
        )

    out = Loaded(source=path.name)
    cache: Dict[str, Mapping[int, str]] = {}
    unreadable: Dict[str, str] = {}

    for record in records:
        try:
            fact = _fact_from(record)
        except (ValueError, TypeError, KeyError) as e:
            out.refused.append(f"malformed record: {e}")
            continue

        if not fact.subject and subject_for is not None:
            fact = replace(fact, subject=subject_for(fact.doc))

        if fact.doc in unreadable:
            out.refused.append(f"{fact.key}: {unreadable[fact.doc]}")
            continue
        if fact.doc not in cache:
            try:
                cache[fact.doc] = pages_for(fact.doc)
            except Exception as e:
                unreadable[fact.doc] = f"could not open {fact.doc}: {e}"
                out.refused.append(f"{fact.key}: {unreadable[fact.doc]}")
                continue

        before = store.count()
        try:
            store.add(fact, cache[fact.doc])
        except CitationError as e:
            out.refused.append(str(e))
            continue
        # The store is idempotent on content, so a fact already held leaves
        # the count unchanged. Reporting it separately keeps the numbers honest.
        if store.count() > before:
            out.stored += 1
        else:
            out.already_held += 1

    return out


def pages_from_directory(root: Union[str, Path]) -> Callable[[str], Mapping[int, str]]:
    """Resolve a document name to page text by searching under `root`."""
    root = Path(root)

    def pages_for(doc: str) -> Mapping[int, str]:
        from sanad.agents.pdfpages import read_pages

        matches = list(root.rglob(doc))
        if not matches:
            raise FileNotFoundError(f"no {doc} under {root}")
        return read_pages(matches[0])

    return pages_for


def subject_from_directory(root: Union[str, Path]) -> Callable[[str], str]:
    """Name a company after the folder its filings are kept in.

    `data/filings/aldar/...` means aldar. This is deterministic and involves
    no model: which company a document belongs to is a filing-system fact,
    not a judgement. When the document cannot be found the answer is the empty
    string -- an unknown subject is better than a guessed one.
    """
    root = Path(root)

    def subject_for(doc: str) -> str:
        matches = list(root.rglob(doc))
        if not matches:
            return ""
        parent = matches[0].parent
        return "" if parent == root else parent.name

    return subject_for
