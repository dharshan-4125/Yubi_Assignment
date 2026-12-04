"""Modular day-count convention framework using Decimal arithmetic."""

from abc import ABC, abstractmethod
from calendar import isleap, monthrange
from datetime import date
from decimal import Decimal
from typing import Dict, Optional

from app.conventions.enums import CouponFrequency, DayCountConvention
from app.core.exceptions import UnsupportedConventionError, ValidationError


def _is_end_of_february(d: date) -> bool:
    return d.month == 2 and d.day == monthrange(d.year, 2)[1]


class DayCountCalculator(ABC):
    """Strategy interface for exact day-count fraction calculations."""

    @abstractmethod
    def year_fraction(
        self,
        start_date: date,
        end_date: date,
        ref_start: Optional[date] = None,
        ref_end: Optional[date] = None,
        frequency: Optional[CouponFrequency] = None,
        end_of_month: bool = False,
    ) -> Decimal:
        """Compute exact year fraction from start_date to end_date."""

    @staticmethod
    def _validate_dates(start_date: date, end_date: date) -> None:
        if end_date < start_date:
            raise ValidationError(
                f"end_date ({end_date}) cannot precede start_date ({start_date})."
            )


class ActualActualISDA(DayCountCalculator):
    """Actual/Actual (ISDA): splits across calendar years with 365/366 denominators."""

    def year_fraction(
        self,
        start_date: date,
        end_date: date,
        ref_start: Optional[date] = None,
        ref_end: Optional[date] = None,
        frequency: Optional[CouponFrequency] = None,
        end_of_month: bool = False,
    ) -> Decimal:
        self._validate_dates(start_date, end_date)
        if start_date == end_date:
            return Decimal("0")

        if start_date.year == end_date.year:
            denom = Decimal("366" if isleap(start_date.year) else "365")
            return Decimal((end_date - start_date).days) / denom

        total = Decimal("0")
        # First partial year
        year_end = date(start_date.year + 1, 1, 1)
        denom_start = Decimal("366" if isleap(start_date.year) else "365")
        total += Decimal((year_end - start_date).days) / denom_start

        # Full intermediate years
        for y in range(start_date.year + 1, end_date.year):
            total += Decimal("1")

        # Final partial year
        year_start = date(end_date.year, 1, 1)
        denom_end = Decimal("366" if isleap(end_date.year) else "365")
        total += Decimal((end_date - year_start).days) / denom_end
        return total


class ActualActualICMA(DayCountCalculator):
    """Actual/Actual (ICMA): actual days divided by (frequency * reference period days)."""

    def year_fraction(
        self,
        start_date: date,
        end_date: date,
        ref_start: Optional[date] = None,
        ref_end: Optional[date] = None,
        frequency: Optional[CouponFrequency] = None,
        end_of_month: bool = False,
    ) -> Decimal:
        self._validate_dates(start_date, end_date)
        if start_date == end_date:
            return Decimal("0")

        if ref_start is None or ref_end is None or frequency is None or frequency == CouponFrequency.ZERO:
            return ActualActualISDA().year_fraction(start_date, end_date)

        ref_days = (ref_end - ref_start).days
        if ref_days <= 0:
            return ActualActualISDA().year_fraction(start_date, end_date)

        m = Decimal(frequency.periods_per_year)
        actual_days = Decimal((end_date - start_date).days)
        return actual_days / (m * Decimal(ref_days))


class Actual360(DayCountCalculator):
    """Actual/360 day-count convention."""

    def year_fraction(
        self,
        start_date: date,
        end_date: date,
        ref_start: Optional[date] = None,
        ref_end: Optional[date] = None,
        frequency: Optional[CouponFrequency] = None,
        end_of_month: bool = False,
    ) -> Decimal:
        self._validate_dates(start_date, end_date)
        return Decimal((end_date - start_date).days) / Decimal("360")


class Actual365Fixed(DayCountCalculator):
    """Actual/365 Fixed day-count convention."""

    def year_fraction(
        self,
        start_date: date,
        end_date: date,
        ref_start: Optional[date] = None,
        ref_end: Optional[date] = None,
        frequency: Optional[CouponFrequency] = None,
        end_of_month: bool = False,
    ) -> Decimal:
        self._validate_dates(start_date, end_date)
        return Decimal((end_date - start_date).days) / Decimal("365")


class Thirty360US(DayCountCalculator):
    """30/360 US (Bond Basis) with ISDA/SIFMA February EOM rules."""

    def year_fraction(
        self,
        start_date: date,
        end_date: date,
        ref_start: Optional[date] = None,
        ref_end: Optional[date] = None,
        frequency: Optional[CouponFrequency] = None,
        end_of_month: bool = False,
    ) -> Decimal:
        self._validate_dates(start_date, end_date)
        if start_date == end_date:
            return Decimal("0")

        y1, m1, d1 = start_date.year, start_date.month, start_date.day
        y2, m2, d2 = end_date.year, end_date.month, end_date.day

        if _is_end_of_february(start_date) and _is_end_of_february(end_date):
            d2 = 30
        if _is_end_of_february(start_date):
            d1 = 30
        if d2 == 31 and d1 >= 30:
            d2 = 30
        if d1 == 31:
            d1 = 30

        days = 360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1)
        return Decimal(days) / Decimal("360")


class ThirtyE360(DayCountCalculator):
    """30E/360 (Eurobond Basis)."""

    def year_fraction(
        self,
        start_date: date,
        end_date: date,
        ref_start: Optional[date] = None,
        ref_end: Optional[date] = None,
        frequency: Optional[CouponFrequency] = None,
        end_of_month: bool = False,
    ) -> Decimal:
        self._validate_dates(start_date, end_date)
        if start_date == end_date:
            return Decimal("0")

        y1, m1, d1 = start_date.year, start_date.month, min(start_date.day, 30)
        y2, m2, d2 = end_date.year, end_date.month, min(end_date.day, 30)

        days = 360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1)
        return Decimal(days) / Decimal("360")


_DAY_COUNT_REGISTRY: Dict[DayCountConvention, DayCountCalculator] = {
    DayCountConvention.ACT_ACT_ISDA: ActualActualISDA(),
    DayCountConvention.ACT_ACT_ICMA: ActualActualICMA(),
    DayCountConvention.ACT_360: Actual360(),
    DayCountConvention.ACT_365_FIXED: Actual365Fixed(),
    DayCountConvention.THIRTY_360_US: Thirty360US(),
    DayCountConvention.THIRTY_E_360: ThirtyE360(),
}


def get_day_count_calculator(convention: DayCountConvention) -> DayCountCalculator:
    """Return the DayCountCalculator strategy for the given convention."""
    calc = _DAY_COUNT_REGISTRY.get(convention)
    if calc is None:
        raise UnsupportedConventionError(
            f"Unsupported day-count convention: {convention}",
            details={"day_count_convention": str(convention)},
        )
    return calc


def year_fraction(
    start_date: date,
    end_date: date,
    convention: DayCountConvention,
    ref_start: Optional[date] = None,
    ref_end: Optional[date] = None,
    frequency: Optional[CouponFrequency] = None,
    end_of_month: bool = False,
) -> Decimal:
    """Compute exact Decimal year fraction using the specified convention."""
    return get_day_count_calculator(convention).year_fraction(
        start_date=start_date,
        end_date=end_date,
        ref_start=ref_start,
        ref_end=ref_end,
        frequency=frequency,
        end_of_month=end_of_month,
    )
