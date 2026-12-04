"""Core fixed-rate bond DCF pricing engine using high-precision Decimal arithmetic."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, getcontext
from typing import List, Optional, Tuple

from app.conventions.day_count import year_fraction
from app.conventions.enums import CompoundingConvention, CouponFrequency, PriceType
from app.core.exceptions import PricingError, UnsupportedConventionError
from app.pricing.schedule import GeneratedSchedule, ScheduleFlow, generate_schedule
from app.schemas.bond import BondBase

# Ensure 28-digit Decimal precision globally for financial math
getcontext().prec = 28


@dataclass(frozen=True)
class PricedCashFlow:
    flow: ScheduleFlow
    year_fraction_from_settlement: Decimal
    discount_factor: Decimal
    present_value: Decimal
    is_ex_coupon: bool


@dataclass(frozen=True)
class PricingResult:
    bond_id: str
    market_yield: Decimal
    dirty_price: Decimal
    clean_price: Decimal
    accrued_interest: Decimal
    price: Decimal
    schedule_hash: str
    cache_hit: bool
    priced_flows: Tuple[PricedCashFlow, ...]


def compute_discount_factor(
    t: Decimal,
    market_yield: Decimal,
    compounding: CompoundingConvention,
    frequency: CouponFrequency,
) -> Decimal:
    """Compute exact Decimal discount factor for year fraction t >= 0."""
    if t < Decimal("0"):
        raise PricingError(f"Negative year fraction t={t} encountered in discounting.")
    if t == Decimal("0"):
        return Decimal("1")

    if compounding == CompoundingConvention.PERIODIC:
        m = Decimal(frequency.periods_per_year)
        base = Decimal("1") + (market_yield / m)
        if base <= Decimal("0"):
            raise PricingError(
                f"Yield {market_yield} violates periodic compounding domain (1 + y/m <= 0).",
                details={"market_yield": str(market_yield), "m": str(m)},
            )
        exponent = -m * t
        return (exponent * base.ln()).exp()

    if compounding == CompoundingConvention.ANNUAL:
        base = Decimal("1") + market_yield
        if base <= Decimal("0"):
            raise PricingError(
                f"Yield {market_yield} violates annual compounding domain (1 + y <= 0).",
                details={"market_yield": str(market_yield)},
            )
        return (-t * base.ln()).exp()

    if compounding == CompoundingConvention.CONTINUOUS:
        return (-market_yield * t).exp()

    raise UnsupportedConventionError(f"Unsupported compounding convention: {compounding}")


def compute_accrued_interest(
    bond: BondBase,
    schedule: GeneratedSchedule,
) -> Tuple[Decimal, Optional[int]]:
    """
    Compute accrued interest at bond.settlement_date.
    Returns (accrued_interest, ex_coupon_period_index_if_any).
    """
    is_zero = bond.coupon_frequency == CouponFrequency.ZERO or bond.coupon_rate == Decimal("0")
    if is_zero:
        return Decimal("0"), None

    s_date = bond.settlement_date
    for flow in schedule.flows:
        if flow.accrual_start <= s_date < flow.payment_date:
            # Check ex-coupon rule
            if bond.ex_coupon_days > 0 and (flow.payment_date - s_date).days <= bond.ex_coupon_days:
                rem_alpha = year_fraction(
                    start_date=s_date,
                    end_date=flow.accrual_end,
                    convention=bond.day_count_convention,
                    ref_start=flow.ref_start,
                    ref_end=flow.ref_end,
                    frequency=bond.coupon_frequency,
                    end_of_month=bond.end_of_month,
                )
                return -(bond.face_value * bond.coupon_rate * rem_alpha), flow.period_index

            if s_date == flow.accrual_start:
                return Decimal("0"), None

            accrued_end = min(s_date, flow.accrual_end)
            alpha = year_fraction(
                start_date=flow.accrual_start,
                end_date=accrued_end,
                convention=bond.day_count_convention,
                ref_start=flow.ref_start,
                ref_end=flow.ref_end,
                frequency=bond.coupon_frequency,
                end_of_month=bond.end_of_month,
            )
            return bond.face_value * bond.coupon_rate * alpha, None

    return Decimal("0"), None


def price_bond(
    bond: BondBase,
    market_yield: Optional[Decimal] = None,
    use_cache: bool = True,
) -> PricingResult:
    """
    Price a bond from first principles using DCF valuation.
    """
    y = market_yield if market_yield is not None else bond.market_yield
    if y is None:
        raise PricingError(
            f"No market_yield provided for bond '{bond.bond_id}'.",
            details={"bond_id": bond.bond_id},
        )

    schedule, cache_hit = generate_schedule(bond, use_cache=use_cache)
    accrued, ex_coupon_idx = compute_accrued_interest(bond, schedule)

    s_date = bond.settlement_date
    priced_flows: List[PricedCashFlow] = []
    dirty_price = Decimal("0")

    for flow in schedule.flows:
        if flow.payment_date <= s_date:
            continue

        is_ex = ex_coupon_idx is not None and flow.period_index == ex_coupon_idx
        t_i = year_fraction(
            start_date=s_date,
            end_date=flow.payment_date,
            convention=bond.day_count_convention,
            ref_start=flow.ref_start,
            ref_end=flow.ref_end,
            frequency=bond.coupon_frequency,
            end_of_month=bond.end_of_month,
        )
        df_i = compute_discount_factor(
            t=t_i,
            market_yield=y,
            compounding=bond.compounding_convention,
            frequency=bond.coupon_frequency,
        )
        effective_cf = flow.principal_amount if is_ex else flow.total_cash_flow
        pv_i = effective_cf * df_i
        dirty_price += pv_i
        priced_flows.append(
            PricedCashFlow(
                flow=flow,
                year_fraction_from_settlement=t_i,
                discount_factor=df_i,
                present_value=pv_i,
                is_ex_coupon=is_ex,
            )
        )

    if not priced_flows:
        raise PricingError(
            f"No remaining cash flows after settlement_date {s_date} for bond '{bond.bond_id}'."
        )

    clean_price = dirty_price - accrued
    quoted_price = clean_price if bond.price_type == PriceType.CLEAN else dirty_price

    return PricingResult(
        bond_id=bond.bond_id,
        market_yield=y,
        dirty_price=dirty_price,
        clean_price=clean_price,
        accrued_interest=accrued,
        price=quoted_price,
        schedule_hash=schedule.schedule_hash,
        cache_hit=cache_hit,
        priced_flows=tuple(priced_flows),
    )
