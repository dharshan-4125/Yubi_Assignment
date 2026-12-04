"""Duration, convexity, DV01, current yield, and parallel shift sensitivity analytics."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, Optional

from app.conventions.enums import CompoundingConvention, CouponFrequency
from app.pricing.engine import PricingResult, price_bond
from app.schemas.bond import BondBase


@dataclass(frozen=True)
class RiskMetricsResult:
    pricing: PricingResult
    current_yield: Optional[Decimal]
    macaulay_duration: Decimal
    modified_duration: Decimal
    dv01: Decimal
    convexity: Decimal
    diagnostics: Dict[str, Any]


def compute_risk_metrics(
    bond: BondBase,
    market_yield: Optional[Decimal] = None,
) -> RiskMetricsResult:
    """
    Compute Macaulay duration, Modified duration, DV01, Convexity, and Current Yield
    consistent with the bond's cash-flow and compounding conventions.
    """
    pricing = price_bond(bond, market_yield=market_yield, use_cache=True)
    y = pricing.market_yield
    dirty = pricing.dirty_price
    clean = pricing.clean_price

    if dirty <= Decimal("0"):
        raise ValueError("Cannot compute duration/convexity when dirty_price <= 0.")

    # Current yield
    is_zero = bond.coupon_frequency == CouponFrequency.ZERO or bond.coupon_rate == Decimal("0")
    if is_zero or clean <= Decimal("0"):
        current_yield: Optional[Decimal] = None
    else:
        current_yield = (bond.face_value * bond.coupon_rate) / clean

    # Macaulay duration = sum(t_i * PV_i) / dirty_price
    weighted_t = sum(
        (pf.year_fraction_from_settlement * pf.present_value for pf in pricing.priced_flows),
        Decimal("0"),
    )
    mac_dur = weighted_t / dirty

    comp = bond.compounding_convention
    m = Decimal(bond.coupon_frequency.periods_per_year)

    if comp == CompoundingConvention.PERIODIC:
        denom = Decimal("1") + (y / m)
        mod_dur = mac_dur / denom
        conv_sum = sum(
            (
                pf.year_fraction_from_settlement
                * (pf.year_fraction_from_settlement + Decimal("1") / m)
                * pf.present_value
                for pf in pricing.priced_flows
            ),
            Decimal("0"),
        )
        convexity = conv_sum / (dirty * denom * denom)
    elif comp == CompoundingConvention.ANNUAL:
        denom = Decimal("1") + y
        mod_dur = mac_dur / denom
        conv_sum = sum(
            (
                pf.year_fraction_from_settlement
                * (pf.year_fraction_from_settlement + Decimal("1"))
                * pf.present_value
                for pf in pricing.priced_flows
            ),
            Decimal("0"),
        )
        convexity = conv_sum / (dirty * denom * denom)
    else:  # CONTINUOUS
        mod_dur = mac_dur
        conv_sum = sum(
            (
                (pf.year_fraction_from_settlement ** 2) * pf.present_value
                for pf in pricing.priced_flows
            ),
            Decimal("0"),
        )
        convexity = conv_sum / dirty

    # Analytical DV01: dollar change for 1 bp (0.0001) yield move
    dv01 = mod_dur * dirty * Decimal("0.0001")

    # Numerical central-difference cross-check (1 bp)
    dy = Decimal("0.0001")
    p_up = price_bond(bond, market_yield=y + dy, use_cache=True).dirty_price
    p_dn = price_bond(bond, market_yield=y - dy, use_cache=True).dirty_price
    dv01_num = (p_dn - p_up) / Decimal("2")
    conv_num = (p_up - Decimal("2") * dirty + p_dn) / (dirty * dy * dy)

    return RiskMetricsResult(
        pricing=pricing,
        current_yield=current_yield,
        macaulay_duration=mac_dur,
        modified_duration=mod_dur,
        dv01=dv01,
        convexity=convexity,
        diagnostics={
            "numerical_dv01_1bp": str(dv01_num),
            "numerical_convexity_1bp": str(conv_num),
            "dv01_diff": str(abs(dv01 - dv01_num)),
        },
    )
