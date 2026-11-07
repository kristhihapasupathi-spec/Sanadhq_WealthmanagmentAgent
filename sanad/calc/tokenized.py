"""Arithmetic for tokenized assets. No chain, no wallet, no token.

The Tokenization Desk exists because of an asymmetry. A tokenized building or
sukuk is issued with cryptographic rigour and described with none: the
offering document makes factual claims about value, yield and liquidity that
no independent party checks against the sponsor's audited accounts. The
enforcement actions in this market have been about misrepresentation, not
about broken smart contracts.

Three calculations, all of them deliberately dull:

**The fee stack.** A wrapper's fees appear in three different places in a
document and are never added up for the reader. The marketed yield is gross.
What reaches the holder is not, and the difference decides whether the thing
meets the client's stated return requirement at all.

**Liquidity as observed, not as advertised.** Tokenization is sold on
instant exit. Where an observed figure exists it wins; where it does not, the
brochure's number is used and the output says it is unverified. We never
upgrade a marketing claim into a fact by repeating it.

**Breach, not advice.** `suitability_breaches` reports where an offering
contradicts the client's own signed policy and stops there. It does not say
whether to buy, because saying so is a regulated activity and this is not a
licensed firm. Every breach cites the policy line it breaks, so the client
can trace it to a document they signed. A finding they cannot trace is an
opinion wearing a uniform.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional

from sanad.calc.rules import Profile


@dataclass(frozen=True)
class TokenOffering:
    """What an offering document claims. Claims, not facts."""

    token_id: str
    asset: str
    sponsor: str
    claimed_asset_value: Decimal
    tokens_issued: Decimal
    gross_yield: Decimal
    fees: Dict[str, Decimal] = field(default_factory=dict)
    advertised_days_to_exit: Optional[int] = None
    # What the market actually showed. None means nobody has measured it,
    # which is itself worth saying out loud.
    observed_days_to_exit: Optional[int] = None
    instrument_kind: str = "token"

    @property
    def days_to_exit(self) -> Optional[int]:
        """Observed beats advertised. A brochure is not evidence."""
        if self.observed_days_to_exit is not None:
            return self.observed_days_to_exit
        return self.advertised_days_to_exit

    @property
    def exit_is_verified(self) -> bool:
        return self.observed_days_to_exit is not None


@dataclass(frozen=True)
class Breach:
    """One place where an offering contradicts the client's own policy."""

    kind: str                 # instrument | return | liquidity | concentration
    detail: str               # what the figures are
    policy: str               # the policy line it breaks
    verified: bool = True     # False when it rests on an unverified claim


def fee_drag(offering: TokenOffering) -> Decimal:
    """Every fee in the wrapper, added up once."""
    return sum(offering.fees.values(), Decimal(0))


def net_yield(offering: TokenOffering) -> Decimal:
    """What reaches the holder, which is the only yield that matters."""
    return offering.gross_yield - fee_drag(offering)


def backing_supported(
    claimed: Decimal,
    filed_value: Decimal,
    filed_decimals: int = 0,
    filed_scale: Decimal = Decimal(1),
) -> bool:
    """Is the claimed asset value contained in what the sponsor actually filed?

    The same containment rule the publish gate uses. A filed figure printed
    to the nearest million states a band, not a point: AED 100mn means
    99.5-100.5mn. A claim inside that band is supported; one outside it is
    not, in either direction. Understating is rarer than overstating but just
    as much a mismatch, and usually means the token covers only part of the
    asset -- which the buyer needs told.
    """
    filed = filed_value * filed_scale if filed_value < filed_scale else filed_value
    quantum = (Decimal(10) ** -filed_decimals) * filed_scale
    half = quantum / 2
    return (filed - half) <= claimed <= (filed + half)


def suitability_breaches(
    offering: TokenOffering,
    profile: Profile,
    weight: Decimal,
) -> List[Breach]:
    """Where this offering contradicts what the client already wrote down.

    `weight` is the proposed share of the portfolio. Note what this function
    does not do: it does not score, rank or conclude. It lists breaches and
    leaves the decision with the people licensed to make it.
    """
    out: List[Breach] = []

    # 1. Is this kind of instrument permitted at all?
    if (profile.permitted_instruments
            and offering.instrument_kind not in profile.permitted_instruments):
        permitted = ", ".join(sorted(profile.permitted_instruments))
        out.append(Breach(
            kind="instrument",
            detail=f"{offering.instrument_kind} is not in the permitted list "
                   f"({permitted})",
            policy="Permitted instruments, as signed on the IPS",
        ))

    # 2. Does the net yield clear the required return?
    if profile.required_return is not None:
        net = net_yield(offering)
        if net < profile.required_return:
            out.append(Breach(
                kind="return",
                detail=f"net {net:%} after {fee_drag(offering):%} of fees, "
                       f"against a required {profile.required_return:%} "
                       f"(gross was {offering.gross_yield:%})",
                policy="Required return",
            ))

    # 3. Can the client get out inside the policy window?
    if profile.max_days_to_exit is not None and offering.days_to_exit is not None:
        days = offering.days_to_exit
        if days > profile.max_days_to_exit:
            out.append(Breach(
                kind="liquidity",
                detail=f"{days} days to exit against a {profile.max_days_to_exit}"
                       f"-day limit",
                policy="Maximum days to exit",
                verified=offering.exit_is_verified,
            ))

    # 4. One building is one issuer. A token wrapper is not diversification.
    if profile.single_issuer_limit is not None and weight > profile.single_issuer_limit:
        out.append(Breach(
            kind="concentration",
            detail=f"{weight:%} of the portfolio in {offering.sponsor} against "
                   f"a {profile.single_issuer_limit:%} single-issuer limit",
            policy="Single-issuer limit",
        ))

    return out
