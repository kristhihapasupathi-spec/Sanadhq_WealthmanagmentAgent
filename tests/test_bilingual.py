"""Cross-checking the Arabic and English versions of one filing.

A UAE listed company publishes the same accounts twice, in two languages.
They are supposed to say the same thing. Nobody reads both.

The first real run over Emirates NBD's Q3 2026 statements found two places
where they do not, so the cases below are not invented: they are the shapes
that actually turned up, written down so they cannot come back.
"""

import re
from decimal import Decimal

import pytest

from sanad.agents.bilingual import (
    Discrepancy,
    Review,
    compare_pages,
    digits_of,
    patterns,
    separator_twin,
    to_decimal,
)


# ── reading a number out of either language ───────────────────────────────

def test_a_plain_number_reads_as_itself():
    assert to_decimal("13,168") == Decimal("13168")


def test_a_decimal_number_keeps_its_fraction():
    assert to_decimal("13.168") == Decimal("13.168")


def test_arabic_indic_digits_read_as_numbers():
    """Some filings set their figures in ٠١٢٣. They are the same numbers."""
    assert to_decimal("١٣,١٦٨") == Decimal("13168")


def test_a_number_in_brackets_is_still_that_number():
    """Accounts write negatives in brackets; the pairing is on the digits."""
    assert digits_of("(13,168)") == "13168"
    assert digits_of("13,168") == "13168"


# ── the separator confusion, which is what the live run found ─────────────

def test_a_comma_and_a_point_over_the_same_digits_are_twins():
    assert separator_twin("13.168", "13,168")
    assert separator_twin("13,168", "13.168")


def test_the_same_number_written_the_same_way_is_not_a_twin():
    """A twin is a suspected typo. An exact match is not a finding."""
    assert not separator_twin("13,168", "13,168")


def test_different_digits_are_not_twins():
    assert not separator_twin("13,168", "13,169")
    assert not separator_twin("13.168", "1,316.8")


def test_the_real_pair_from_emirates_nbd_is_caught():
    """Arabic said 13.168 where English said 13,168: a thousandfold apart."""
    ar = "مصروفات الفائدة ومصروفات مشابهة (13.168 ) (11,537 ) (34,190 )"
    en = "Interest and similar expense (13,168) (11,537) (34,190)"
    found = compare_pages(ar, en, page=5)
    seps = [d for d in found if d.kind == "separator"]
    assert len(seps) == 1
    assert seps[0].arabic == "13.168"
    assert seps[0].english == "13,168"
    assert seps[0].page == 5


def test_a_separator_finding_says_how_far_apart_the_two_readings_are():
    """A reader needs to know whether the typo matters. Here, 1000x."""
    ar, en = "(13.168 )", "(13,168)"
    d = [x for x in compare_pages(ar, en, page=5) if x.kind == "separator"][0]
    assert d.ratio == Decimal("1000")


def test_figures_that_agree_produce_no_finding():
    ar = "21,496 18,673 57,699 52,467"
    en = "21,496 18,673 57,699 52,467"
    assert compare_pages(ar, en, page=5) == []


# ── figures present in one version only ───────────────────────────────────

def test_a_figure_only_in_the_english_is_reported():
    found = compare_pages("100 200", "100 200 300", page=7)
    only = [d for d in found if d.kind == "english_only"]
    assert len(only) == 1 and only[0].english == "300"


def test_a_figure_only_in_the_arabic_is_reported():
    found = compare_pages("100 200 400", "100 200", page=7)
    only = [d for d in found if d.kind == "arabic_only"]
    assert len(only) == 1 and only[0].arabic == "400"


def test_a_separator_twin_is_not_also_reported_as_missing():
    """One fault, one finding. Reporting it three ways is noise."""
    found = compare_pages("(13.168 )", "(13,168)", page=5)
    assert [d.kind for d in found] == ["separator"]


# ── the period header, the other thing the live run found ─────────────────

def test_a_year_stated_in_one_version_but_not_the_other_is_flagged():
    """Arabic page 8 said 2024 where the English said 2026."""
    ar = "لفترة الثلاثة أشهر المنتهية في 30 سبتمبر 2024"
    en = "FOR THE NINE MONTHS PERIOD ENDED 30 SEPTEMBER 2026"
    found = compare_pages(ar, en, page=8)
    years = [d for d in found if d.kind == "period"]
    assert len(years) == 1
    assert "2024" in years[0].arabic and "2026" in years[0].english


def test_matching_periods_raise_nothing():
    ar = "لفترة التسعة أشهر المنتهية في 30 سبتمبر 2026"
    en = "FOR THE NINE MONTHS PERIOD ENDED 30 SEPTEMBER 2026"
    assert [d for d in compare_pages(ar, en, page=5) if d.kind == "period"] == []


# ── keeping the noise down, or nobody will use it ─────────────────────────

def test_a_page_number_is_not_treated_as_a_figure():
    assert compare_pages("3 بنك", "3 EMIRATES NBD", page=5) == []


def test_a_note_reference_is_not_treated_as_a_figure():
    """Small bare integers are note numbers, page folios and list markers."""
    found = compare_pages("19 القطاعات", "19 OPERATING SEGMENTS 21", page=23)
    assert found == []


def test_every_finding_says_which_page_it_is_on():
    found = compare_pages("(13.168 )", "(13,168)", page=5)
    assert all(d.page == 5 for d in found)


def test_a_finding_carries_the_words_around_it():
    """So a reader can find it in the document rather than take it on trust."""
    ar = "مصروفات الفائدة ومصروفات مشابهة (13.168 ) ومبالغ أخرى"
    en = "Interest and similar expense (13,168) and other amounts"
    d = compare_pages(ar, en, page=5)[0]
    assert "13.168" in d.arabic_context
    assert "Interest and similar expense" in d.english_context


def test_an_empty_page_pair_is_not_a_finding():
    assert compare_pages("", "", page=1) == []


# ------------------------------------------- the headline must be derived
# The pattern headline is the sentence a reader is actually shown, and it
# asserted two things the first real pair disproved. Against Emirates NBD's
# Q3 2026 statements it said all 156 findings ran Arabic-full-stop to
# English-comma, when one ran the other way (Arabic 3,5 against English 3.5),
# and that each was "out by a factor of 1,000", when that same finding was
# recorded by this module as a factor of 10.
#
# Neither error was visible on a fixture, because a fixture has one direction
# and one ratio. A headline that states more than the findings support is the
# one failure mode this project cannot afford, so it is derived here instead.

def _sep(arabic, english, page, ratio):
    return Discrepancy(kind="separator", page=page, arabic=arabic,
                       english=english, ratio=ratio)


def test_the_headline_does_not_claim_one_direction_when_there_are_two():
    review = Review(pages=2, discrepancies=[
        _sep("13.168", "13,168", 5, Decimal(1000)),
        _sep("1.088", "1,088", 6, Decimal(1000)),
        _sep("3,5", "3.5", 10, Decimal(10)),        # the other way round
    ])
    head = patterns(review)[0].headline
    assert "3" in head, "the headline should still say how many were found"
    assert not re.search(r"writes 3 figures with a full stop", head), (
        "the headline claims every finding runs one way when one runs the other")


def test_the_headline_does_not_claim_one_ratio_when_the_findings_carry_two():
    review = Review(pages=2, discrepancies=[
        _sep("13.168", "13,168", 5, Decimal(1000)),
        _sep("3,5", "3.5", 10, Decimal(10)),
    ])
    head = patterns(review)[0].headline
    assert not re.search(r"each is out by a factor of 1,000", head), (
        "the headline asserts a single ratio the findings do not support")


def test_the_headline_says_the_digits_agree_so_no_value_differs():
    """The honest finding: punctuation differs, the number does not."""
    review = Review(pages=1, discrepancies=[
        _sep("13.168", "13,168", 5, Decimal(1000)),
    ])
    head = patterns(review)[0].headline.lower()
    assert "no value" in head or "digits agree" in head, (
        "a reader cannot tell from this headline whether a figure is actually "
        f"misstated: {head!r}")


def test_a_ratio_reads_as_a_plain_number_not_scientific_notation():
    from decimal import Decimal
    from sanad.agents.bilingual import Discrepancy
    d = Discrepancy(kind="separator", page=5, arabic="13.168", english="13,168",
                    ratio=Decimal("1E+3"))
    assert "a factor of 1,000" in d.line()
    assert "E+" not in d.line()
