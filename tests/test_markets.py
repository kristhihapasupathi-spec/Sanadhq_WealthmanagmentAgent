"""Companies are grouped: the UAE & GCC home market first, then Global holdings."""

from sanad import markets


def test_us_companies_are_global_holdings_and_listed_in_the_us():
    for s in ("apple", "microsoft", "nvidia", "amazon", "alphabet"):
        assert markets.group(s) == markets.GLOBAL
        assert markets.listing(s) == "United States"


def test_uae_and_gcc_companies_are_the_home_market():
    for s in ("aldar", "dib", "enbd", "cbd", "gfh", "airarabia"):
        assert markets.group(s) == markets.HOME
    assert markets.listing("gfh").startswith("Bahrain")
    assert markets.listing("aldar") == "UAE"


def test_home_market_is_listed_first():
    order = markets.ordered(["apple", "dib", "microsoft", "aldar"])
    assert order == ["aldar", "dib", "apple", "microsoft"]
