"""Independent numerical reference tests for pricing, YTM solver, risk, and elasticity."""

from datetime import date
from decimal import Decimal
import math
import pytest

from app.analytics.elasticity import BondDemandModel
from app.analytics.risk import compute_risk_metrics
from app.conventions.enums import (
    BusinessDayConvention,
    CompoundingConvention,
    CouponFrequency,
    DayCountConvention,
    HolidayCalendarType,
    PriceType,
)
from app.pricing.engine import price_bond
from app.pricing.ytm_solver import solve_ytm
from app.schemas.bond import BondBase


def _independent_reference_dcf(
    face: float,
    coupon_rate: float,
    m: int,
    n_periods: int,
    y: float,
    t_first: float,
) -> tuple[float, float, float]:
    """
    Independent closed-form / first-principles float64 reference implementation
    (completely separate from production Decimal code).
    Returns (dirty_price, macaulay_duration, modified_duration).
    """
    c = face * coupon_rate / m
    dirty = 0.0
    weighted_t = 0.0
    for k in range(n_periods):
        t_k = t_first + k / m
        cf_k = c + (face if k == n_periods - 1 else 0.0)
        pv_k = cf_k / ((1.0 + y / m) ** (m * t_k))
        dirty += pv_k
        weighted_t += t_k * pv_k
    mac = weighted_t / dirty
    mod = mac / (1.0 + y / m)
    return dirty, mac, mod


def test_par_bond_on_coupon_date_equals_face_value(standard_bond):
    # standard_bond: 5% semiannual, 30/360 US, settlement 2026-07-15 (exact coupon date), y=5%
    res = price_bond(standard_bond, market_yield=Decimal("0.05"))
    assert res.accrued_interest == Decimal("0")
    assert abs(res.clean_price - Decimal("1000.00")) < Decimal("1e-10")
    assert abs(res.dirty_price - Decimal("1000.00")) < Decimal("1e-10")


def test_independent_reference_between_coupon_dates():
    # 6% semiannual bond, 30/360 US, issue 2025-01-15, settle 2026-04-15 (halfway: 90 days = 0.25 yr)
    # Maturity 2028-01-15 -> remaining coupons: 2026-07-15 (t=0.25), 2027-01-15 (t=0.75), 2027-07-15 (t=1.25), 2028-01-15 (t=1.75)
    bond = BondBase(
        bond_id="REF-BETWEEN-2028",
        bond_name="Reference Bond 6% 2028",
        issuer="Reference Issuer",
        currency="USD",
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.06"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2025, 1, 15),
        settlement_date=date(2026, 4, 15),
        maturity_date=date(2028, 1, 15),
        day_count_convention=DayCountConvention.THIRTY_360_US,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        holiday_calendar=HolidayCalendarType.NONE,
        compounding_convention=CompoundingConvention.PERIODIC,
        market_yield=Decimal("0.048"),
    )
    risk = compute_risk_metrics(bond)
    ref_dirty, ref_mac, ref_mod = _independent_reference_dcf(
        face=1000.0, coupon_rate=0.06, m=2, n_periods=4, y=0.048, t_first=0.25
    )
    # Accrued interest = 1000 * 0.06 * (90/360) = 15.0
    assert abs(risk.pricing.accrued_interest - Decimal("15.0")) < Decimal("1e-10")
    assert abs(float(risk.pricing.dirty_price) - ref_dirty) < 1e-8
    assert abs(float(risk.pricing.clean_price) - (ref_dirty - 15.0)) < 1e-8
    assert abs(float(risk.macaulay_duration) - ref_mac) < 1e-8
    assert abs(float(risk.modified_duration) - ref_mod) < 1e-8


def test_zero_coupon_bond_analytical_reference():
    bond = BondBase(
        bond_id="REF-ZERO-2029",
        bond_name="Zero Coupon 2029",
        issuer="US Treasury",
        currency="USD",
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0"),
        coupon_frequency=CouponFrequency.ZERO,
        issue_date=date(2024, 1, 15),
        settlement_date=date(2026, 1, 15),
        maturity_date=date(2029, 1, 15),
        day_count_convention=DayCountConvention.THIRTY_360_US,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        holiday_calendar=HolidayCalendarType.NONE,
        compounding_convention=CompoundingConvention.PERIODIC,
        market_yield=Decimal("0.045"),
    )
    res = price_bond(bond)
    # t = 3.0 years, m = 2 (street convention) -> P = 1000 / (1 + 0.045/2)^6
    expected = 1000.0 / ((1.0 + 0.045 / 2.0) ** 6)
    assert res.accrued_interest == Decimal("0")
    assert len(res.priced_flows) == 1
    assert abs(float(res.clean_price) - expected) < 1e-8


def test_negative_market_yield(standard_bond):
    res = price_bond(standard_bond, market_yield=Decimal("-0.015"))
    # Negative yield -> price strictly above par + remaining coupons
    assert res.clean_price > Decimal("1000.00")


@pytest.mark.parametrize(
    "compounding",
    [
        CompoundingConvention.PERIODIC,
        CompoundingConvention.ANNUAL,
        CompoundingConvention.CONTINUOUS,
    ],
)
def test_ytm_solver_round_trip(standard_bond, compounding):
    bond = standard_bond.model_copy(update={"compounding_convention": compounding})
    true_y = Decimal("0.06375")
    priced = price_bond(bond, market_yield=true_y)
    solved = solve_ytm(bond, target_price=priced.clean_price, price_type=PriceType.CLEAN)
    assert solved.status == "CONVERGED"
    assert solved.ytm is not None
    assert abs(solved.ytm - true_y) < Decimal("1e-9")


def test_ytm_solver_failure_modes(standard_bond):
    # Impossible negative target price
    sol_neg = solve_ytm(standard_bond, target_price=Decimal("-10"), price_type=PriceType.DIRTY)
    assert sol_neg.status == "INVALID_DOMAIN"
    assert sol_neg.ytm is None

    # Price way above sum of undiscounted cash flows -> requires yield < -m -> BRACKET_FAILED
    sol_huge = solve_ytm(standard_bond, target_price=Decimal("500000"), price_type=PriceType.DIRTY)
    assert sol_huge.status == "BRACKET_FAILED"
    assert sol_huge.ytm is None


def test_elasticity_analytical_vs_numerical():
    model = BondDemandModel(
        baseline_demand=5000.0,
        reference_price=1000.0,
        elasticity=1.65,
        base_yield=0.05,
        yield_sensitivity=2.0,
        spread_bps=40.0,
        spread_sensitivity=0.5,
    )
    res = model.evaluate(price=980.0, yield_val=0.052)
    assert abs(res.analytical_elasticity - 1.65) < 1e-12
    assert abs(res.analytical_elasticity - res.numerical_elasticity) < 1e-6
    assert res.estimated_demand > 5000.0
