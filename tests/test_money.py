"""Money layer tests — units, precision and the refusal to guess."""

from decimal import Decimal

import pytest

from sanad.calc.money import (
    D, Figure, MoneyError, as_pct, bp, pct, round_to, safe_div, to_units, total,
)


def test_floats_do_not_lose_precision():
    # The reason SANAD uses Decimal: 0.1 + 0.2 must be 0.3.
    assert D(0.1) + D(0.2) == Decimal("0.3")
    assert D(0.1) == Decimal("0.1")


def test_bad_input_is_refused_not_coerced():
    with pytest.raises(MoneyError, match="Not a number"):
        D("about three million")


@pytest.mark.parametrize("value,unit,expected", [
    (1, "units", "1"), (1, "thousands", "1000"),
    ("1.2", "millions", "1200000"), (2, "BILLIONS", "2000000000"),
])
def test_unit_normalisation(value, unit, expected):
    assert to_units(value, unit) == Decimal(expected)


def test_unknown_unit_is_refused():
    with pytest.raises(MoneyError, match="Unknown unit"):
        to_units(100, "lakhs")


def test_basis_points_and_percentages():
    assert bp(200) == Decimal("0.02")
    assert bp(25) == Decimal("0.0025")
    assert pct("4.5") == Decimal("0.045")
    assert as_pct("0.045") == Decimal("4.50")


def test_rounding_is_half_up_not_bankers():
    # Python's round() would give 2 here; a financial report should show 2.5 -> 3.
    assert round_to("2.5", 0) == Decimal("3")
    assert round_to("0.125", 2) == Decimal("0.13")


def test_safe_div_returns_none_rather_than_zero_or_infinity():
    assert safe_div(10, 4) == Decimal("2.5")
    assert safe_div(10, 0) is None
    assert safe_div(0, 0) is None


def test_figure_normalises_and_cites():
    f = Figure(Decimal("1.24"), unit="millions", currency="AED", page=34,
               label="Lease liabilities")
    assert f.units == Decimal("1240000.00")
    assert "p.34" in f.cite()
    assert "AED" in f.cite()


def test_figure_rejects_an_unknown_unit():
    with pytest.raises(MoneyError):
        Figure(Decimal(1), unit="crore")


def test_totalling_mixed_currencies_is_refused():
    figures = [Figure(Decimal(100), currency="AED"), Figure(Decimal(100), currency="USD")]
    with pytest.raises(MoneyError, match="mixed currencies"):
        total(figures)


def test_total_normalises_units_before_summing():
    figures = [Figure(Decimal(1), unit="millions"), Figure(Decimal(500), unit="thousands")]
    assert total(figures) == Decimal("1500000")


def test_total_of_nothing_is_zero():
    assert total([]) == Decimal(0)


def test_expected_currency_is_enforced():
    with pytest.raises(MoneyError, match="Expected AED"):
        total([Figure(Decimal(100), currency="USD")], currency="AED")
