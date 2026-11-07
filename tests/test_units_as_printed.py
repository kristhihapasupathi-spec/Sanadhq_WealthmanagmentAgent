"""A model must never rescale a figure, and must not be forced to.

The first live run over Aldar's audited derivative note read 202,907 from a
table headed AED '000 and reported it as 202.907 AED_MN. The arithmetic was
right, which is not the point: the project's rule is that no language model
touches these numbers, and dividing by a thousand is touching them.

The cause was the schema. It offered AED_BN, AED_MN and AED and nothing for
thousands, so a model reading a table in thousands had no honest option. The
fix is to let it say what the page says.
"""

from decimal import Decimal

from sanad.agents.evidence import SCALES, Fact, normalised
from sanad.agents.filings import SCHEMA, SYSTEM


def _fact(value, unit):
    return Fact(key="total_debt", value=Decimal(value), unit=unit, period="FY2025",
                doc="d.pdf", page=1, quote="q", agent="filings-reader")


def test_thousands_are_a_unit_the_store_understands():
    assert "AED_000" in SCALES


def test_a_figure_in_thousands_normalises_to_the_same_amount_as_millions():
    """202,907 thousand and 202.907 million are the same money."""
    assert normalised(_fact("202907", "AED_000")) == normalised(_fact("202.907", "AED_MN"))


def test_the_whole_scale_ladder_agrees_on_one_amount():
    one_billion = normalised(_fact("1", "AED_BN"))
    assert normalised(_fact("1000", "AED_MN")) == one_billion
    assert normalised(_fact("1000000", "AED_000")) == one_billion
    assert normalised(_fact("1000000000", "AED")) == one_billion


def test_the_schema_offers_thousands_so_a_model_need_not_convert():
    assert "AED_000" in SCHEMA


def test_the_schema_forbids_rescaling_in_so_many_words():
    """An option the model is not told to prefer is an option it will not take."""
    low = SCHEMA.lower()
    assert "do not convert" in low or "never convert" in low


def test_the_system_prompt_says_the_calculator_does_the_scaling():
    low = SYSTEM.lower()
    assert "convert" in low or "rescale" in low
