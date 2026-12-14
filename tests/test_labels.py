"""What a person reads: dates and figure names in plain language.

Inside SANAD a balance-sheet date is `AT-2025-12-31` and a figure is
`total_cet1_capital`, because those sort, compare and match exactly. A reader
should see "31 Dec 2025" and "CET1 capital". These tests hold the translation
in one place, and hold it to one rule: translating must never change a number
or hide what was missing.
"""

from sanad.labels import day, figure, plain, when


def test_a_balance_sheet_date_reads_as_a_date():
    assert when("AT-2025-12-31") == "31 Dec 2025"
    assert when("AT-2026-09-30") == "30 Sep 2026"


def test_a_financial_year_is_left_as_written():
    assert when("FY2025") == "FY2025"


def test_an_unknown_period_passes_through_untouched():
    assert when("H1-2026") == "H1-2026"


def test_known_figures_get_their_conventional_names():
    assert figure("total_cet1_capital") == "CET1 capital"
    assert figure("cbuae_minimum_car") == "CBUAE minimum total capital ratio"
    assert figure("rwa_credit_risk") == "credit risk-weighted assets"


def test_an_unlisted_figure_is_readable_with_acronyms_kept():
    assert figure("adjusted_ebitda_margin") == "adjusted EBITDA margin"


def test_plain_rewrites_dates_and_keys_but_not_numbers():
    raw = ("no agent has read total_cet1_capital (AT-2026-09-30), "
           "rwa_market_risk (AT-2026-09-30); 16.6% against 14.57%")
    out = plain(raw)
    assert out == ("no agent has read CET1 capital (30 Sep 2026), "
                   "market risk-weighted assets (30 Sep 2026); 16.6% against 14.57%")


def test_plain_leaves_file_names_alone():
    raw = "read emirates_nbd_financial_statements_q3_2026_arabic.pdf page 7"
    assert plain(raw) == raw


def test_a_calendar_date_reads_as_a_date():
    assert day("2026-12-09") == "9 Dec 2026"
    assert day("not a date") == "not a date"


def test_the_brief_a_person_reads_carries_no_machine_dates_or_keys():
    from sanad.agents.brief import build_brief, render_text
    from sanad.skills import fixtures as fx
    text = render_text(build_brief(fx.routed_store(), "a-listed-bank", as_at="2026-12-10"))
    assert "AT-20" not in text
    assert "total_cet1_capital" not in text
    assert "31 Dec 2025" in text
