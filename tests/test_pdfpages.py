"""Page-level text extraction. Page numbers are the whole point: a citation the
reader cannot check is worth nothing, so text must stay attached to its page."""

from pathlib import Path

import pytest

from sanad.agents.pdfpages import read_pages

FILINGS = Path(__file__).resolve().parent.parent / "data" / "filings" / "aldar"
PRESENTATION = FILINGS / "aldar-fy2025-results-presentation.pdf"

pytestmark = pytest.mark.skipif(
    not PRESENTATION.exists(), reason="real Aldar filing not downloaded"
)


def test_numbers_pages_from_one():
    pages = read_pages(PRESENTATION)
    assert min(pages) == 1


def test_reads_every_page_of_the_document():
    assert len(read_pages(PRESENTATION)) == 54


def test_keeps_text_on_the_page_it_came_from():
    pages = read_pages(PRESENTATION)
    hits = [n for n, t in pages.items() if "Debt Maturity Profile" in t]
    assert len(hits) == 1, f"expected one debt maturity page, got {hits}"


def test_reads_a_page_range_only():
    pages = read_pages(PRESENTATION, first=26, last=28)
    assert sorted(pages) == [26, 27, 28]
