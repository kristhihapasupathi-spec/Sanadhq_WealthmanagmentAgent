"""Tokenized assets, checked the same way everything else here is checked.

A tokenized building or sukuk comes with an offering document that makes
factual claims: what the asset is worth, what it yields, how fast you can get
out. The token itself is cryptographically sound and those claims are
typically nobody's job to verify. The regulator's own enforcement in this
market has been about misrepresentation, not broken code.

So the Tokenization Desk does not mint, hold or trade anything. It checks
three things a buyer cannot easily check alone:

1. **Does the claimed backing match the sponsor's own audited filing?**
2. **What is the yield after the wrapper's fees?** The gross figure is what
   gets marketed; the fee stack is in the document and rarely added up.
3. **Does this contradict what the client already wrote down?** Not "is this
   a good idea" -- that is advice, and advice is regulated. Only: does it
   breach the client's own signed policy.

The third is the important one for keeping on the right side of the line. A
breach report says "this contradicts your stated 30-day liquidity
requirement". It never says "buy" or "do not buy".
"""

from datetime import date
from decimal import Decimal

import pytest

from sanad.calc.rules import Profile
from sanad.calc.tokenized import (
    TokenOffering,
    backing_supported,
    fee_drag,
    net_yield,
    suitability_breaches,
)


def offering(**over):
    base = dict(
        token_id="TOK-PROP-001",
        asset="A residential tower, Dubai Marina",
        sponsor="DEV_A",
        claimed_asset_value=Decimal("100000000"),
        tokens_issued=Decimal("100000"),
        gross_yield=Decimal("0.08"),
        fees={"platform": Decimal("0.015"), "management": Decimal("0.0125"),
              "custody": Decimal("0.005")},
        advertised_days_to_exit=1,
        observed_days_to_exit=None,
        instrument_kind="token",
    )
    base.update(over)
    return TokenOffering(**base)


def profile(**over):
    base = dict(
        client_ref="FATIMA",
        single_issuer_limit=Decimal("0.30"),
        max_days_to_exit=30,
        required_return=Decimal("0.06"),
        permitted_instruments={"share", "sukuk", "etf", "cash"},
    )
    base.update(over)
    return Profile(**base)


# --------------------------------------------------------------- the fee stack
def test_the_fee_stack_is_added_up():
    """Three fees in three places in the document is how a 3.25% drag hides."""
    assert fee_drag(offering()) == Decimal("0.0325")


def test_net_yield_is_gross_less_the_whole_stack():
    assert net_yield(offering()) == Decimal("0.0475")


def test_a_yield_that_clears_gross_can_fail_net():
    """The marketed 8% clears a 6% requirement. The 4.75% the client
    actually receives does not. This is the single most useful line the
    desk produces."""
    o, p = offering(), profile()
    assert o.gross_yield > p.required_return
    assert net_yield(o) < p.required_return
    kinds = {b.kind for b in suitability_breaches(o, p, weight=Decimal("0.10"))}
    assert "return" in kinds


def test_no_fees_means_no_drag():
    assert fee_drag(offering(fees={})) == Decimal(0)
    assert net_yield(offering(fees={})) == Decimal("0.08")


# ------------------------------------------------------------------- liquidity
def test_the_advertised_exit_is_not_trusted_when_an_observed_one_exists():
    """Dubai token series have shown thin books and wide spreads. Where a
    real figure exists it overrides the brochure."""
    o = offering(advertised_days_to_exit=1, observed_days_to_exit=95)
    breaches = suitability_breaches(o, profile(), weight=Decimal("0.10"))
    liq = [b for b in breaches if b.kind == "liquidity"]
    assert liq, "a 95-day exit against a 30-day policy must breach"
    assert "95" in liq[0].detail


def test_the_advertised_exit_is_used_when_nothing_better_is_known():
    o = offering(advertised_days_to_exit=1, observed_days_to_exit=None)
    breaches = suitability_breaches(o, profile(), weight=Decimal("0.10"))
    assert not [b for b in breaches if b.kind == "liquidity"]


def test_an_unverified_liquidity_claim_is_marked_as_such():
    o = offering(observed_days_to_exit=None)
    breaches = suitability_breaches(o, profile(), weight=Decimal("0.10"))
    assert all(b.verified for b in breaches if b.kind != "liquidity")


# --------------------------------------------------------------- instrument fit
def test_an_instrument_the_policy_does_not_permit_breaches():
    breaches = suitability_breaches(offering(), profile(), weight=Decimal("0.10"))
    kinds = {b.kind for b in breaches}
    assert "instrument" in kinds


def test_a_policy_that_permits_tokens_does_not_breach_on_instrument():
    p = profile(permitted_instruments={"share", "sukuk", "token"})
    breaches = suitability_breaches(offering(), p, weight=Decimal("0.10"))
    assert "instrument" not in {b.kind for b in breaches}


# ----------------------------------------------------------------- concentration
def test_one_building_is_one_issuer_for_concentration_purposes():
    """A tokenized tower is not diversification. A 40% weight against a 30%
    single-issuer limit breaches, token wrapper or not."""
    breaches = suitability_breaches(offering(), profile(), weight=Decimal("0.40"))
    conc = [b for b in breaches if b.kind == "concentration"]
    assert conc
    assert "40" in conc[0].detail


def test_a_small_weight_does_not_breach_concentration():
    breaches = suitability_breaches(offering(), profile(), weight=Decimal("0.05"))
    assert not [b for b in breaches if b.kind == "concentration"]


# ------------------------------------------------------- backing vs the filing
def test_backing_inside_the_filed_range_is_supported():
    """The filing says AED 100mn to the nearest million, so the band is
    99.5-100.5mn. A claim of 100mn sits inside it."""
    assert backing_supported(Decimal("100000000"),
                             filed_value=Decimal("100000000"),
                             filed_decimals=0, filed_scale=Decimal("1000000"))


def test_backing_above_the_filed_range_is_not_supported():
    """The headline failure mode: the offering marks the asset up and the
    filing does not support it."""
    assert not backing_supported(Decimal("130000000"),
                                 filed_value=Decimal("100000000"),
                                 filed_decimals=0,
                                 filed_scale=Decimal("1000000"))


def test_rounding_is_not_treated_as_a_discrepancy():
    """Same lesson as the evidence store: a figure printed to fewer decimals
    is not a conflict, it is a rounder figure."""
    assert backing_supported(Decimal("100400000"),
                             filed_value=Decimal("100"),
                             filed_decimals=0,
                             filed_scale=Decimal("1000000"))


def test_a_claim_below_the_filed_range_is_also_flagged():
    """Understating is rarer but just as much a mismatch, and it usually
    means the token covers only part of the asset -- which the buyer needs
    to be told."""
    assert not backing_supported(Decimal("60000000"),
                                 filed_value=Decimal("100000000"),
                                 filed_decimals=0,
                                 filed_scale=Decimal("1000000"))


# ------------------------------------------------------------- the whole report
def test_a_clean_offering_against_a_matching_policy_raises_nothing():
    """The check must be capable of passing, or it is not a check."""
    o = offering(fees={}, gross_yield=Decimal("0.07"),
                 observed_days_to_exit=5, instrument_kind="sukuk")
    p = profile(permitted_instruments={"sukuk"})
    assert suitability_breaches(o, p, weight=Decimal("0.05")) == []


def test_every_breach_says_which_policy_line_it_breaks():
    """A breach a client cannot trace to their own signed document is an
    opinion wearing a uniform."""
    for b in suitability_breaches(offering(), profile(), weight=Decimal("0.40")):
        assert b.policy, f"{b.kind} cites no policy line"
        assert b.detail


def test_the_report_never_recommends():
    """The regulated line: we report breaches of the client's own policy and
    do not tell them what to do about it."""
    banned = ("buy", "sell", "recommend", "should", "advise", "suitable for")
    for b in suitability_breaches(offering(), profile(), weight=Decimal("0.40")):
        text = f"{b.detail} {b.policy}".lower()
        for word in banned:
            assert word not in text, f"{b.kind} contains advice: {word!r}"
