"""Property-based and correctness-invariant tests using Hypothesis."""

from datetime import date
from decimal import Decimal
from hypothesis import given, settings, strategies as st

from app.conventions.enums import (
    BusinessDayConvention,
    CompoundingConvention,
    CouponFrequency,
    DayCountConvention,
    HolidayCalendarType,
)
from app.pricing.batch import run_batch_pricing
from app.pricing.engine import price_bond
from app.pricing.schedule import SCHEDULE_CACHE, generate_schedule
from app.schemas.bond import BondBase


def _make_bond(coupon_rate: Decimal, freq: CouponFrequency, dcc: DayCountConvention) -> BondBase:
    return BondBase(
        bond_id="PROP-BOND",
        bond_name="Property Test Bond",
        issuer="Prop Issuer",
        currency="USD",
        face_value=Decimal("1000.00"),
        coupon_rate=coupon_rate,
        coupon_frequency=freq,
        issue_date=date(2024, 3, 15),
        settlement_date=date(2026, 6, 1),
        maturity_date=date(2029, 3, 15),
        day_count_convention=dcc,
        business_day_convention=BusinessDayConvention.FOLLOWING,
        holiday_calendar=HolidayCalendarType.WEEKEND_ONLY,
        compounding_convention=CompoundingConvention.PERIODIC,
        market_yield=Decimal("0.05"),
    )


@settings(max_examples=25)
@given(
    coupon=st.decimals(min_value="0.00", max_value="0.15", places=4),
    y=st.decimals(min_value="-0.02", max_value="0.25", places=4),
    freq=st.sampled_from(
        [CouponFrequency.ANNUAL, CouponFrequency.SEMIANNUAL, CouponFrequency.QUARTERLY]
    ),
    dcc=st.sampled_from(
        [
            DayCountConvention.ACT_ACT_ISDA,
            DayCountConvention.ACT_360,
            DayCountConvention.ACT_365_FIXED,
            DayCountConvention.THIRTY_360_US,
            DayCountConvention.THIRTY_E_360,
        ]
    ),
)
def test_clean_plus_accrued_equals_dirty_and_dcf_sum(coupon, y, freq, dcc):
    bond = _make_bond(coupon, freq, dcc)
    res = price_bond(bond, market_yield=y)
    # Invariant 5: Clean + Accrued == Dirty
    assert abs((res.clean_price + res.accrued_interest) - res.dirty_price) < Decimal("1e-20")
    # Invariant 4: Dirty price == sum(PV_i)
    pv_sum = sum((pf.present_value for pf in res.priced_flows), Decimal("0"))
    assert abs(res.dirty_price - pv_sum) < Decimal("1e-20")
    # Invariant 7: All discount factors > 0
    assert all(pf.discount_factor > Decimal("0") for pf in res.priced_flows)


@settings(max_examples=20)
@given(
    coupon=st.decimals(min_value="0.01", max_value="0.12", places=4),
    y_low=st.decimals(min_value="0.00", max_value="0.10", places=4),
    delta=st.decimals(min_value="0.0001", max_value="0.05", places=4),
)
def test_monotonicity_for_positive_cashflow_fixed_bond(coupon, y_low, delta):
    # Restricted to conventional positive-cash-flow fixed-rate bullet bonds
    bond = _make_bond(coupon, CouponFrequency.SEMIANNUAL, DayCountConvention.THIRTY_360_US)
    p_low = price_bond(bond, market_yield=y_low).dirty_price
    p_high = price_bond(bond, market_yield=y_low + delta).dirty_price
    assert p_high < p_low


def test_cached_vs_uncached_and_batch_parity(standard_bond):
    SCHEDULE_CACHE.clear()
    uncached, hit1 = generate_schedule(standard_bond, use_cache=False)
    assert hit1 is False
    _, hit2 = generate_schedule(standard_bond, use_cache=True)
    cached, hit3 = generate_schedule(standard_bond, use_cache=True)
    assert hit2 is False and hit3 is True
    assert uncached == cached

    single = price_bond(standard_bond, market_yield=Decimal("0.055"))
    items = [(standard_bond, standard_bond.bond_id, Decimal("0.055"), None)] * 5

    res_par, _, _ = run_batch_pricing(items, parallel=True, use_vectorized=False)
    res_vec, _, _ = run_batch_pricing(items, parallel=False, use_vectorized=True)

    for r in res_par:
        assert r.status == "OK"
        assert r.clean_price == single.clean_price
        assert r.dirty_price == single.dirty_price

    for r in res_vec:
        assert r.status == "OK"
        assert abs(r.clean_price - single.clean_price) < Decimal("1e-7")
        assert abs(r.dirty_price - single.dirty_price) < Decimal("1e-7")
