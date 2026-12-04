"""Bond instrument schema with strict domain validation."""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, field_validator, model_validator

from app.conventions.enums import (
    BusinessDayConvention,
    CompoundingConvention,
    CouponFrequency,
    DayCountConvention,
    HolidayCalendarType,
    PriceType,
    ScheduleDirection,
    StubType,
)


class BondBase(BaseModel):
    """Core bond term-sheet specification."""

    bond_id: str = Field(..., min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.\-]+$")
    bond_name: str = Field(..., min_length=1, max_length=160)
    issuer: str = Field(..., min_length=1, max_length=160)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    face_value: Decimal = Field(default=Decimal("1000.00"), gt=Decimal("0"), le=Decimal("1000000000000"))
    coupon_rate: Decimal = Field(..., ge=Decimal("0"), le=Decimal("1.0"))
    coupon_frequency: CouponFrequency = Field(default=CouponFrequency.SEMIANNUAL)
    issue_date: date
    settlement_date: date
    maturity_date: date
    redemption_value: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("1000000000000"))

    # Term-sheet conventions
    day_count_convention: DayCountConvention = Field(default=DayCountConvention.THIRTY_360_US)
    business_day_convention: BusinessDayConvention = Field(default=BusinessDayConvention.FOLLOWING)
    holiday_calendar: HolidayCalendarType = Field(default=HolidayCalendarType.US_SIFMA)
    compounding_convention: CompoundingConvention = Field(default=CompoundingConvention.PERIODIC)
    price_type: PriceType = Field(default=PriceType.CLEAN)
    schedule_direction: ScheduleDirection = Field(default=ScheduleDirection.BACKWARD)
    stub_type: StubType = Field(default=StubType.SHORT_FIRST)
    end_of_month: bool = Field(default=False)
    settlement_lag: int = Field(default=2, ge=0, le=30)
    ex_coupon_days: int = Field(default=0, ge=0, le=30)

    # Market quote
    market_yield: Optional[Decimal] = Field(default=None, gt=Decimal("-1.0"), le=Decimal("5.0"))

    # Optional call/put provisions (metadata validated; option-embedded lattice pricing explicitly rejected)
    call_date: Optional[date] = None
    call_price: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    put_date: Optional[date] = None
    put_price: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    option_pricing_enabled: bool = Field(default=False)

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, v: str) -> str:
        if not v.isalpha():
            raise ValueError("Currency must be a 3-letter ISO code.")
        return v.upper()

    @model_validator(mode="after")
    def validate_bond_consistency(self) -> "BondBase":
        if self.redemption_value is None:
            self.redemption_value = self.face_value

        if self.maturity_date <= self.issue_date:
            raise ValueError("maturity_date must be strictly after issue_date.")
        if self.settlement_date < self.issue_date:
            raise ValueError("settlement_date cannot precede issue_date.")
        if self.settlement_date >= self.maturity_date:
            raise ValueError("settlement_date must be strictly before maturity_date.")

        if self.coupon_frequency == CouponFrequency.ZERO and self.coupon_rate != Decimal("0"):
            raise ValueError("Zero-coupon frequency requires coupon_rate == 0.")

        if self.option_pricing_enabled:
            raise ValueError(
                "Unsupported convention: option-embedded (callable/putable) lattice pricing is not supported; "
                "set option_pricing_enabled=False for option-free DCF valuation."
            )

        if self.call_date is not None:
            if not (self.issue_date < self.call_date < self.maturity_date):
                raise ValueError("call_date must be strictly between issue_date and maturity_date.")
            if self.call_price is None:
                raise ValueError("call_price is required when call_date is specified.")

        if self.put_date is not None:
            if not (self.issue_date < self.put_date < self.maturity_date):
                raise ValueError("put_date must be strictly between issue_date and maturity_date.")
            if self.put_price is None:
                raise ValueError("put_price is required when put_date is specified.")

        return self


class BondCreate(BondBase):
    """Payload to create a new bond instrument."""
    pass


class BondResponse(BondBase):
    """Persisted bond instrument response."""

    id: int
    convention_version: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BondListResponse(BaseModel):
    """Paginated bond list response."""

    items: list[BondResponse]
    total: int
    limit: int
    offset: int
