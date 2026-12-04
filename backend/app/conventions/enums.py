"""Enumerations for supported bond market conventions."""

from enum import Enum


class DayCountConvention(str, Enum):
    ACT_ACT_ISDA = "ACT_ACT_ISDA"
    ACT_ACT_ICMA = "ACT_ACT_ICMA"
    ACT_360 = "ACT_360"
    ACT_365_FIXED = "ACT_365_FIXED"
    THIRTY_360_US = "THIRTY_360_US"
    THIRTY_E_360 = "THIRTY_E_360"


class CouponFrequency(str, Enum):
    ANNUAL = "ANNUAL"
    SEMIANNUAL = "SEMIANNUAL"
    QUARTERLY = "QUARTERLY"
    MONTHLY = "MONTHLY"
    ZERO = "ZERO"

    @property
    def periods_per_year(self) -> int:
        mapping = {
            CouponFrequency.ANNUAL: 1,
            CouponFrequency.SEMIANNUAL: 2,
            CouponFrequency.QUARTERLY: 4,
            CouponFrequency.MONTHLY: 12,
            CouponFrequency.ZERO: 2,  # Street convention compounding for zero-coupon
        }
        return mapping[self]

    @property
    def months_per_period(self) -> int:
        mapping = {
            CouponFrequency.ANNUAL: 12,
            CouponFrequency.SEMIANNUAL: 6,
            CouponFrequency.QUARTERLY: 3,
            CouponFrequency.MONTHLY: 1,
            CouponFrequency.ZERO: 0,
        }
        return mapping[self]


class BusinessDayConvention(str, Enum):
    UNADJUSTED = "UNADJUSTED"
    FOLLOWING = "FOLLOWING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"
    PRECEDING = "PRECEDING"


class HolidayCalendarType(str, Enum):
    NONE = "NONE"
    WEEKEND_ONLY = "WEEKEND_ONLY"
    US_SIFMA = "US_SIFMA"
    TARGET2 = "TARGET2"
    IN_MUMBAI = "IN_MUMBAI"


class CompoundingConvention(str, Enum):
    PERIODIC = "PERIODIC"
    ANNUAL = "ANNUAL"
    CONTINUOUS = "CONTINUOUS"


class ScheduleDirection(str, Enum):
    BACKWARD = "BACKWARD"
    FORWARD = "FORWARD"


class StubType(str, Enum):
    NONE = "NONE"
    SHORT_FIRST = "SHORT_FIRST"
    LONG_FIRST = "LONG_FIRST"
    SHORT_LAST = "SHORT_LAST"
    LONG_LAST = "LONG_LAST"


class PriceType(str, Enum):
    CLEAN = "CLEAN"
    DIRTY = "DIRTY"
