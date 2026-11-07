"""Caching extracted page text.

`sanad verify` runs every working skill. One of them cross-checks two 35-page
PDFs, and extracting them each time took the whole command past two minutes
— long enough to be painful in a live demo, which is where it would be seen.

Extraction is pure: the same PDF always yields the same text. So it is cached
on disk, keyed by the file's content. The risks a cache brings are staleness
and corruption, and both are tested here, because a cache that quietly serves
the wrong text is far worse than a slow one.
"""

import json

import pytest

from sanad.agents import pdfpages
from sanad.agents.pdfpages import cache_key, read_pages


class FakeReader:
    """Counts extractions, so the tests can see whether the cache was used."""

    calls = 0

    def __init__(self, path):
        FakeReader.calls += 1
        self.pages = [FakePage(f"text of page {i}") for i in range(1, 4)]


class FakePage:
    def __init__(self, text):
        self._t = text

    def extract_text(self):
        return self._t


@pytest.fixture
def pdf(tmp_path, monkeypatch):
    f = tmp_path / "doc.pdf"
    f.write_bytes(b"%PDF-1.4 original")
    FakeReader.calls = 0
    monkeypatch.setattr(pdfpages, "PdfReader", FakeReader)
    monkeypatch.setattr(pdfpages, "CACHE_DIR", tmp_path / "cache")
    return f


def test_the_first_read_extracts(pdf):
    pages = read_pages(pdf)
    assert pages[1] == "text of page 1"
    assert FakeReader.calls == 1


def test_the_second_read_does_not_extract_again(pdf):
    read_pages(pdf)
    read_pages(pdf)
    assert FakeReader.calls == 1


def test_the_cached_text_is_identical(pdf):
    first = read_pages(pdf)
    second = read_pages(pdf)
    assert first == second


def test_changing_the_file_invalidates_the_cache(pdf):
    """Staleness is the cache's real danger: serving yesterday's document."""
    read_pages(pdf)
    pdf.write_bytes(b"%PDF-1.4 a different document entirely")
    read_pages(pdf)
    assert FakeReader.calls == 2


def test_a_different_file_gets_its_own_entry(pdf, tmp_path):
    other = tmp_path / "other.pdf"
    other.write_bytes(b"%PDF-1.4 other")
    read_pages(pdf)
    read_pages(other)
    assert FakeReader.calls == 2


def test_a_corrupt_cache_file_falls_back_to_extracting(pdf):
    """A damaged cache must cost time, never correctness."""
    read_pages(pdf)
    key = cache_key(pdf)
    (pdfpages.CACHE_DIR / f"{key}.json").write_text("{not json", encoding="utf-8")
    pages = read_pages(pdf)
    assert pages[1] == "text of page 1"
    assert FakeReader.calls == 2


def test_an_unwritable_cache_directory_does_not_break_reading(pdf, monkeypatch):
    """The cache is an optimisation. It may never be a reason to fail."""
    def boom(*a, **k):
        raise OSError("read-only filesystem")
    monkeypatch.setattr(pdfpages, "_write_cache", boom)
    assert read_pages(pdf)[1] == "text of page 1"


def test_a_page_range_still_works_and_still_caches(pdf):
    assert read_pages(pdf, first=2, last=3) == {2: "text of page 2", 3: "text of page 3"}
    assert read_pages(pdf, first=1, last=1) == {1: "text of page 1"}
    assert FakeReader.calls == 1       # one extraction serves every range


def test_pages_are_numbered_from_one(pdf):
    with pytest.raises(ValueError):
        read_pages(pdf, first=0)


def test_the_cache_can_be_turned_off(pdf):
    read_pages(pdf)
    read_pages(pdf, use_cache=False)
    assert FakeReader.calls == 2


def test_the_key_is_the_content_not_the_name(pdf, tmp_path):
    """Two copies of one document share an entry; a rename does not defeat it."""
    twin = tmp_path / "renamed.pdf"
    twin.write_bytes(pdf.read_bytes())
    assert cache_key(pdf) == cache_key(twin)


def test_the_cache_file_is_readable_json(pdf):
    read_pages(pdf)
    written = json.loads((pdfpages.CACHE_DIR / f"{cache_key(pdf)}.json").read_text(encoding="utf-8"))
    assert written["pages"]["1"] == "text of page 1"
