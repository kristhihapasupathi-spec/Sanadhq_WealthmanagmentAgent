"""Loading a run's output into the durable store.

A JSON file of facts is a record of one run. The store is where facts from
every run live together, and it is the only place a conflict between two
documents can show up at all.

The load re-verifies every citation against the PDF rather than trusting the
JSON. The file was written by this system, but a file on disk can be edited,
and a fact that cannot be traced back to a page must not enter the store just
because it arrived in a familiar format.
"""

import json
from decimal import Decimal

import pytest

from sanad.agents.ingest import Loaded, load_evidence
from sanad.agents.store import SqliteEvidenceStore

PAGES = {7: "Gross debt was 25,187 million as at 31 December 2025."}


def _record(**over):
    rec = {
        "key": "gross_debt",
        "value": "25187",
        "unit": "AED_MN",
        "period": "FY2025",
        "doc": "deck.pdf",
        "page": 7,
        "quote": "Gross debt was 25,187 million",
        "agent": "filings-reader",
        "note": "",
    }
    rec.update(over)
    return rec


def _write(tmp_path, records):
    path = tmp_path / "facts.json"
    path.write_text(json.dumps(records), encoding="utf-8")
    return path


def _pages_for(doc):
    return PAGES


def test_it_loads_a_fact_into_the_store(tmp_path):
    store = SqliteEvidenceStore(":memory:")
    path = _write(tmp_path, [_record()])

    out = load_evidence(path, store, pages_for=_pages_for)

    assert out.stored == 1
    assert store.get("gross_debt", "FY2025").value == Decimal("25187")


def test_it_re_verifies_the_citation_and_refuses_a_bad_one(tmp_path):
    """A JSON file can be edited. The page is the authority, not the file."""
    store = SqliteEvidenceStore(":memory:")
    path = _write(tmp_path, [_record(quote="a sentence that is not on the page")])

    out = load_evidence(path, store, pages_for=_pages_for)

    assert out.stored == 0
    assert len(out.refused) == 1
    assert "not on that page" in out.refused[0]


def test_a_refused_fact_does_not_stop_the_rest_loading(tmp_path):
    store = SqliteEvidenceStore(":memory:")
    path = _write(tmp_path, [_record(quote="not there"), _record()])

    out = load_evidence(path, store, pages_for=_pages_for)

    assert out.stored == 1
    assert len(out.refused) == 1


def test_loading_the_same_file_twice_stores_nothing_new(tmp_path):
    """Re-ingesting must not inflate the count."""
    store = SqliteEvidenceStore(":memory:")
    path = _write(tmp_path, [_record()])

    load_evidence(path, store, pages_for=_pages_for)
    second = load_evidence(path, store, pages_for=_pages_for)

    assert store.count() == 1
    assert second.already_held == 1
    assert second.stored == 0


def test_a_missing_pdf_is_reported_not_raised(tmp_path):
    store = SqliteEvidenceStore(":memory:")
    path = _write(tmp_path, [_record(doc="gone.pdf")])

    def no_pages(doc):
        raise FileNotFoundError(doc)

    out = load_evidence(path, store, pages_for=no_pages)
    assert out.stored == 0
    assert any("gone.pdf" in r for r in out.refused)


def test_the_page_text_is_fetched_once_per_document(tmp_path):
    """Re-extracting a 258-page PDF for every fact would take minutes."""
    store = SqliteEvidenceStore(":memory:")
    path = _write(tmp_path, [_record(), _record(key="net_debt"), _record(key="cash")])
    calls = []

    def counting(doc):
        calls.append(doc)
        return PAGES

    load_evidence(path, store, pages_for=counting)
    assert calls == ["deck.pdf"]


def test_a_record_missing_a_required_field_is_refused_not_crashed(tmp_path):
    store = SqliteEvidenceStore(":memory:")
    broken = _record()
    del broken["unit"]
    path = _write(tmp_path, [broken])

    out = load_evidence(path, store, pages_for=_pages_for)
    assert out.stored == 0
    assert len(out.refused) == 1


def test_it_reports_which_file_it_read(tmp_path):
    store = SqliteEvidenceStore(":memory:")
    path = _write(tmp_path, [_record()])
    out = load_evidence(path, store, pages_for=_pages_for)
    assert out.source == path.name


def test_a_file_that_is_not_a_list_is_rejected_clearly(tmp_path):
    store = SqliteEvidenceStore(":memory:")
    path = tmp_path / "facts.json"
    path.write_text(json.dumps({"not": "a list"}), encoding="utf-8")

    with pytest.raises(ValueError, match="list"):
        load_evidence(path, store, pages_for=_pages_for)


# ------------------------------------------- which company a fact is about

def test_the_subject_is_taken_from_the_record_when_present(tmp_path):
    store = SqliteEvidenceStore(":memory:")
    path = _write(tmp_path, [_record(subject="aldar")])

    load_evidence(path, store, pages_for=_pages_for)

    assert store.get("gross_debt", "FY2025", subject="aldar") is not None


def test_a_record_without_a_subject_gets_one_from_the_resolver(tmp_path):
    """The older runs predate the subject field; the folder still knows."""
    store = SqliteEvidenceStore(":memory:")
    path = _write(tmp_path, [_record()])

    load_evidence(path, store, pages_for=_pages_for,
                  subject_for=lambda doc: "emaar")

    assert store.get("gross_debt", "FY2025", subject="emaar") is not None


def test_a_record_with_a_subject_is_not_overridden_by_the_resolver(tmp_path):
    store = SqliteEvidenceStore(":memory:")
    path = _write(tmp_path, [_record(subject="aldar")])

    load_evidence(path, store, pages_for=_pages_for,
                  subject_for=lambda doc: "wrong")

    assert store.get("gross_debt", "FY2025", subject="aldar") is not None


def test_the_directory_resolver_names_the_company_after_its_folder(tmp_path):
    from sanad.agents.ingest import subject_from_directory

    (tmp_path / "aldar").mkdir()
    (tmp_path / "aldar" / "deck.pdf").write_bytes(b"%PDF-1.4")

    assert subject_from_directory(tmp_path)("deck.pdf") == "aldar"


def test_the_directory_resolver_is_empty_when_it_cannot_tell(tmp_path):
    """Guessing the company would be worse than admitting it is unknown."""
    from sanad.agents.ingest import subject_from_directory

    assert subject_from_directory(tmp_path)("nowhere.pdf") == ""
