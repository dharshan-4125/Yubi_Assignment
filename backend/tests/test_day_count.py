"""Independently verified tests for all supported day-count conventions."""

from datetime import date
from decimal import Decimal
import pytest

from app.conventions.day_count import year_fraction
from app.conventions.enums import CouponFrequency, DayCountConvention
from app.core.exceptions import ValidationError


def test_act_360():
    yf = year_fraction(date(2026, 1, 1), date(2026, 7, 1), DayCountConvention.ACT_360)
    # Jan(31)+Feb(28)+Mar(31)+Apr(30)+May(31)+Jun(30) = 181 days
    assert yf == Decimal("181") / Decimal("360")


def test_act_365_fixed_ignores_leap_year():
    yf = year_fraction(date(2024, 1, 1), date(2025, 1, 1), DayCountConvention.ACT_365_FIXED)
    assert yf == Decimal("366") / Decimal("365")


def test_act_act_isda_full_leap_and_non_leap_year():
    yf_leap = year_fraction(date(2024, 1, 1), date(2025, 1, 1), DayCountConvention.ACT_ACT_ISDA)
    assert yf_leap == Decimal("1")

    # Split across 2023 (365) and 2024 (366): 31 days in Dec 2023 + 60 days in Jan/Feb 2024 (up to Mar 1)
    yf_split = year_fraction(date(2023, 12, 1), date(2024, 3, 1), DayCountConvention.ACT_ACT_ISDA)
    expected = Decimal("31") / Decimal("365") + Decimal("60") / Decimal("366")
    assert abs(yf_split - expected) < Decimal("1e-18")


def test_act_act_icma_regular_and_stub():
    # Regular semiannual period: Jan 15 to Jul 15
    yf = year_fraction(
        date(2026, 1, 15),
        date(2026, 7, 15),
        DayCountConvention.ACT_ACT_ICMA,
        ref_start=date(2026, 1, 15),
        ref_end=date(2026, 7, 15),
        frequency=CouponFrequency.SEMIANNUAL,
    )
    assert yf == Decimal("0.5")

    # Halfway through a 181-day period -> 90 / (2 * 181)
    yf_accrued = year_fraction(
        date(2026, 1, 15),
        date(2026, 4, 15),
        DayCountConvention.ACT_ACT_ICMA,
        ref_start=date(2026, 1, 15),
        ref_end=date(2026, 7, 15),
        frequency=CouponFrequency.SEMIANNUAL,
    )
    assert yf_accrued == Decimal("90") / (Decimal("2") * Decimal("181"))


def test_thirty_360_us_vs_thirty_e_360():
    # 2026-01-31 to 2026-03-31: both US and E treat 31 -> 30 => 60/360
    d1, d2 = date(2026, 1, 31), date(2026, 3, 31)
    assert year_fraction(d1, d2, DayCountConvention.THIRTY_360_US) == Decimal("60") / Decimal("360")
    assert year_fraction(d1, d2, DayCountConvention.THIRTY_E_360) == Decimal("60") / Decimal("360")

    # 2026-01-15 to 2026-03-31: US keeps d2=31 since d1=15 (<30) => 76/360; E caps d2=30 => 75/360
    d3, d4 = date(2026, 1, 15), date(2026, 3, 31)
    assert year_fraction(d3, d4, DayCountConvention.THIRTY_360_US) == Decimal("76") / Decimal("360")
    assert year_fraction(d3, d4, DayCountConvention.THIRTY_E_360) == Decimal("75") / Decimal("360")


def test_thirty_360_us_feb_eom():
    # Feb 29, 2024 (leap EOM) to Mar 31, 2024 -> d1=30, d2=30 => 30/360
    yf = year_fraction(date(2024, 2, 29), date(2024, 3, 31), DayCountConvention.THIRTY_360_US)
    assert yf == Decimal("30") / Decimal("360")


def test_invalid_date_order_raises():
    with pytest.raises(ValidationError):
        year_fraction(date(2026, 5, 1), date(2026, 4, 1), DayCountConvention.ACT_360)
