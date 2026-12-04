"""Holiday calendars and business-day adjustment strategy classes."""

from abc import ABC, abstractmethod
from datetime import date, timedelta
from functools import lru_cache
from typing import Dict, Set

from app.conventions.enums import BusinessDayConvention, HolidayCalendarType
from app.core.exceptions import UnsupportedConventionError


def _easter_sunday(year: int) -> date:
    """Anonymous Gregorian algorithm for Easter Sunday."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """Return the n-th occurrence (1-indexed) of weekday (0=Mon..6=Sun) in month."""
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset + (n - 1) * 7)


def _last_weekday(year: int, month: int, weekday: int) -> date:
    """Return the last occurrence of weekday in month."""
    if month == 12:
        last_day = date(year, 12, 31)
    else:
        last_day = date(year, month + 1, 1) - timedelta(days=1)
    offset = (last_day.weekday() - weekday) % 7
    return last_day - timedelta(days=offset)


def _observed_us(d: date) -> date:
    """US federal/SIFMA weekend observation rule."""
    if d.weekday() == 5:  # Saturday -> Friday
        return d - timedelta(days=1)
    if d.weekday() == 6:  # Sunday -> Monday
        return d + timedelta(days=1)
    return d


class HolidayCalendar(ABC):
    """Base strategy for holiday calendars."""

    @abstractmethod
    def is_holiday(self, d: date) -> bool:
        """Return True if date d is a non-business holiday (excluding weekends unless checked)."""

    def is_business_day(self, d: date) -> bool:
        """Return True if date d is a valid business day."""
        return d.weekday() < 5 and not self.is_holiday(d)


class NoneCalendar(HolidayCalendar):
    """All calendar days are treated as business days."""

    def is_holiday(self, d: date) -> bool:
        return False

    def is_business_day(self, d: date) -> bool:
        return True


class WeekendOnlyCalendar(HolidayCalendar):
    """Only Saturdays and Sundays are non-business days."""

    def is_holiday(self, d: date) -> bool:
        return False


class USSifmaCalendar(HolidayCalendar):
    """US SIFMA fixed-income market holiday calendar."""

    @lru_cache(maxsize=64)
    def _holidays_for_year(self, year: int) -> Set[date]:
        easter = _easter_sunday(year)
        holidays = {
            _observed_us(date(year, 1, 1)),  # New Year's Day
            _nth_weekday(year, 1, 0, 3),  # MLK Jr. Day (3rd Mon Jan)
            _nth_weekday(year, 2, 0, 3),  # Presidents' Day (3rd Mon Feb)
            easter - timedelta(days=2),  # Good Friday
            _last_weekday(year, 5, 0),  # Memorial Day (Last Mon May)
            _observed_us(date(year, 7, 4)),  # Independence Day
            _nth_weekday(year, 9, 0, 1),  # Labor Day (1st Mon Sep)
            _nth_weekday(year, 10, 0, 2),  # Columbus Day (2nd Mon Oct)
            _observed_us(date(year, 11, 11)),  # Veterans Day
            _nth_weekday(year, 11, 3, 4),  # Thanksgiving (4th Thu Nov)
            _observed_us(date(year, 12, 25)),  # Christmas Day
        }
        if year >= 2021:
            holidays.add(_observed_us(date(year, 6, 19)))  # Juneteenth
        return holidays

    def is_holiday(self, d: date) -> bool:
        return d in self._holidays_for_year(d.year)


class Target2Calendar(HolidayCalendar):
    """Eurozone TARGET2 interbank settlement holiday calendar."""

    @lru_cache(maxsize=64)
    def _holidays_for_year(self, year: int) -> Set[date]:
        easter = _easter_sunday(year)
        return {
            date(year, 1, 1),  # New Year's Day
            easter - timedelta(days=2),  # Good Friday
            easter + timedelta(days=1),  # Easter Monday
            date(year, 5, 1),  # Labour Day
            date(year, 12, 25),  # Christmas Day
            date(year, 12, 26),  # Boxing Day
        }

    def is_holiday(self, d: date) -> bool:
        return d in self._holidays_for_year(d.year)


class IndiaMumbaiCalendar(HolidayCalendar):
    """Core Indian fixed-income (Mumbai) fixed-date national/bank holidays."""

    @lru_cache(maxsize=64)
    def _holidays_for_year(self, year: int) -> Set[date]:
        return {
            date(year, 1, 26),  # Republic Day
            date(year, 5, 1),  # Maharashtra Day
            date(year, 8, 15),  # Independence Day
            date(year, 10, 2),  # Mahatma Gandhi Jayanti
            date(year, 12, 25),  # Christmas Day
        }

    def is_holiday(self, d: date) -> bool:
        return d in self._holidays_for_year(d.year)


_CALENDAR_REGISTRY: Dict[HolidayCalendarType, HolidayCalendar] = {
    HolidayCalendarType.NONE: NoneCalendar(),
    HolidayCalendarType.WEEKEND_ONLY: WeekendOnlyCalendar(),
    HolidayCalendarType.US_SIFMA: USSifmaCalendar(),
    HolidayCalendarType.TARGET2: Target2Calendar(),
    HolidayCalendarType.IN_MUMBAI: IndiaMumbaiCalendar(),
}


def get_calendar(calendar_type: HolidayCalendarType) -> HolidayCalendar:
    """Return the HolidayCalendar strategy for the given type."""
    cal = _CALENDAR_REGISTRY.get(calendar_type)
    if cal is None:
        raise UnsupportedConventionError(
            f"Unsupported holiday calendar: {calendar_type}",
            details={"calendar_type": str(calendar_type)},
        )
    return cal


def is_business_day(d: date, calendar_type: HolidayCalendarType) -> bool:
    """Check if date d is a business day under calendar_type."""
    return get_calendar(calendar_type).is_business_day(d)


class BusinessDayAdjuster(ABC):
    """Base strategy for business-day date adjustment."""

    @abstractmethod
    def adjust(self, d: date, calendar: HolidayCalendar) -> date:
        """Adjust date d according to the convention."""


class UnadjustedAdjuster(BusinessDayAdjuster):
    def adjust(self, d: date, calendar: HolidayCalendar) -> date:
        return d


class FollowingAdjuster(BusinessDayAdjuster):
    def adjust(self, d: date, calendar: HolidayCalendar) -> date:
        cur = d
        while not calendar.is_business_day(cur):
            cur += timedelta(days=1)
        return cur


class PrecedingAdjuster(BusinessDayAdjuster):
    def adjust(self, d: date, calendar: HolidayCalendar) -> date:
        cur = d
        while not calendar.is_business_day(cur):
            cur -= timedelta(days=1)
        return cur


class ModifiedFollowingAdjuster(BusinessDayAdjuster):
    def adjust(self, d: date, calendar: HolidayCalendar) -> date:
        cur = d
        while not calendar.is_business_day(cur):
            cur += timedelta(days=1)
        if cur.month != d.month:
            cur = d
            while not calendar.is_business_day(cur):
                cur -= timedelta(days=1)
        return cur


_ADJUSTER_REGISTRY: Dict[BusinessDayConvention, BusinessDayAdjuster] = {
    BusinessDayConvention.UNADJUSTED: UnadjustedAdjuster(),
    BusinessDayConvention.FOLLOWING: FollowingAdjuster(),
    BusinessDayConvention.MODIFIED_FOLLOWING: ModifiedFollowingAdjuster(),
    BusinessDayConvention.PRECEDING: PrecedingAdjuster(),
}


def adjust_date(
    d: date,
    convention: BusinessDayConvention,
    calendar_type: HolidayCalendarType,
) -> date:
    """Adjust a date using the specified business-day convention and calendar."""
    adjuster = _ADJUSTER_REGISTRY.get(convention)
    if adjuster is None:
        raise UnsupportedConventionError(
            f"Unsupported business-day convention: {convention}",
            details={"business_day_convention": str(convention)},
        )
    calendar = get_calendar(calendar_type)
    return adjuster.adjust(d, calendar)
