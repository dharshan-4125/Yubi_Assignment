"""Pricing, analytics, market data, and scenario schemas."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.conventions.enums import (
    BusinessDayConvention,
    CompoundingConvention,
    CouponFrequency,
    DayCountConvention,
    HolidayCalendarType,
    PriceType,
)
from app.schemas.bond import BondBase


class ConventionSummary(BaseModel):
    day_count_convention: DayCountConvention
    business_day_convention: BusinessDayConvention
    holiday_calendar: HolidayCalendarType
    compounding_convention: CompoundingConvention
    coupon_frequency: CouponFrequency
    price_type: PriceType


class CashFlowItem(BaseModel):
    period_index: int
    accrual_start: date
    accrual_end: date
    payment_date: date
    accrual_factor: Decimal
    coupon_amount: Decimal
    principal_amount: Decimal
    total_cash_flow: Decimal
    year_fraction_from_settlement: Optional[Decimal] = None
    discount_factor: Optional[Decimal] = None
    present_value: Optional[Decimal] = None
    is_stub: bool = False
    is_ex_coupon: bool = False


class CashFlowScheduleRequest(BaseModel):
    bond_id: Optional[str] = None
    bond: Optional[BondBase] = None
    market_yield: Optional[Decimal] = Field(default=None, gt=Decimal("-1.0"), le=Decimal("5.0"))


class CashFlowScheduleResponse(BaseModel):
    bond_id: str
    settlement_date: date
    conventions: ConventionSummary
    schedule_hash: str
    cache_hit: bool
    cash_flows: List[CashFlowItem]


class PricingRequest(BaseModel):
    bond_id: Optional[str] = None
    bond: Optional[BondBase] = None
    market_yield: Optional[Decimal] = Field(default=None, gt=Decimal("-1.0"), le=Decimal("5.0"))
    use_cache: bool = True


class PricingResponse(BaseModel):
    bond_id: str
    pricing_timestamp: datetime
    input_market_parameters: Dict[str, Any]
    conventions: ConventionSummary
    price: Decimal
    accrued_interest: Decimal
    clean_price: Decimal
    dirty_price: Decimal
    status: str
    diagnostics: Dict[str, Any]


class YieldSolveRequest(BaseModel):
    bond_id: Optional[str] = None
    bond: Optional[BondBase] = None
    target_price: Decimal = Field(..., gt=Decimal("0"))
    price_type: PriceType = PriceType.CLEAN
    initial_guess: Optional[float] = Field(default=0.05, gt=-0.95, lt=5.0)


class YieldSolveResponse(BaseModel):
    bond_id: str
    pricing_timestamp: datetime
    input_market_parameters: Dict[str, Any]
    conventions: ConventionSummary
    ytm: Optional[Decimal]
    price: Decimal
    accrued_interest: Decimal
    clean_price: Decimal
    dirty_price: Decimal
    status: str
    diagnostics: Dict[str, Any]


class DurationRequest(BaseModel):
    bond_id: Optional[str] = None
    bond: Optional[BondBase] = None
    market_yield: Optional[Decimal] = Field(default=None, gt=Decimal("-1.0"), le=Decimal("5.0"))


class DurationResponse(BaseModel):
    bond_id: str
    pricing_timestamp: datetime
    input_market_parameters: Dict[str, Any]
    conventions: ConventionSummary
    price: Decimal
    accrued_interest: Decimal
    clean_price: Decimal
    dirty_price: Decimal
    current_yield: Optional[Decimal]
    macaulay_duration: Decimal
    modified_duration: Decimal
    dv01: Decimal
    convexity: Decimal
    status: str
    diagnostics: Dict[str, Any]


class ElasticityParams(BaseModel):
    baseline_demand: float = Field(default=1000.0, gt=0)
    reference_price: Optional[float] = Field(default=None, gt=0)
    elasticity: float = Field(default=1.25, ge=-10.0, le=20.0)
    yield_sensitivity: float = Field(default=0.0, ge=-20.0, le=20.0)
    spread_bps: float = Field(default=0.0, ge=0.0, le=5000.0)
    spread_sensitivity: float = Field(default=0.0, ge=0.0, le=1.0)


class SensitivityRequest(BaseModel):
    bond_id: Optional[str] = None
    bond: Optional[BondBase] = None
    base_yield: Optional[Decimal] = Field(default=None, gt=Decimal("-1.0"), le=Decimal("5.0"))
    shift_bps_list: List[int] = Field(
        default=[-200, -100, -50, -25, 0, 25, 50, 100, 200]
    )
    elasticity_params: Optional[ElasticityParams] = None


class SensitivityPoint(BaseModel):
    shift_bps: int
    yield_value: Decimal
    clean_price: Decimal
    dirty_price: Decimal
    price_change_pct: Decimal
    estimated_demand: Optional[float] = None
    point_elasticity: Optional[float] = None


class SensitivityResponse(BaseModel):
    bond_id: str
    pricing_timestamp: datetime
    input_market_parameters: Dict[str, Any]
    conventions: ConventionSummary
    price: Decimal
    accrued_interest: Decimal
    clean_price: Decimal
    dirty_price: Decimal
    points: List[SensitivityPoint]
    status: str
    diagnostics: Dict[str, Any]


class BatchPricingItem(BaseModel):
    bond_id: Optional[str] = None
    bond: Optional[BondBase] = None
    market_yield: Optional[Decimal] = None


class BatchPricingRequest(BaseModel):
    items: List[BatchPricingItem] = Field(..., min_length=1, max_length=10000)
    parallel: bool = True
    use_vectorized: bool = False


class BatchPricingItemResult(BaseModel):
    bond_id: str
    status: str
    clean_price: Optional[Decimal] = None
    dirty_price: Optional[Decimal] = None
    accrued_interest: Optional[Decimal] = None
    error: Optional[str] = None


class BatchPricingResponse(BaseModel):
    total_items: int
    succeeded: int
    failed: int
    elapsed_ms: float
    throughput_bonds_per_sec: float
    execution_mode: str
    results: List[BatchPricingItemResult]


class MarketDataPointIn(BaseModel):
    instrument_id: str = Field(..., min_length=1, max_length=64)
    curve_name: str = Field(default="DEFAULT", max_length=64)
    tenor_years: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    yield_value: Decimal = Field(..., gt=Decimal("-0.5"), le=Decimal("2.0"))
    reference_rate: Optional[str] = Field(default=None, max_length=32)
    bid_price: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    ask_price: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    timestamp: datetime
    source: str = Field(default="MANUAL", max_length=64)


class MarketDataImportRequest(BaseModel):
    records: List[MarketDataPointIn] = Field(..., min_length=1, max_length=5000)


class MarketDataRecordOut(BaseModel):
    id: int
    instrument_id: str
    curve_name: str
    tenor_years: Optional[float]
    currency: str
    yield_value: Decimal
    reference_rate: Optional[str]
    bid_price: Optional[Decimal]
    ask_price: Optional[Decimal]
    timestamp: datetime
    source: str
    is_stale: bool

    model_config = {"from_attributes": True}


class ScenarioRequest(BaseModel):
    bond_id: Optional[str] = None
    bond: Optional[BondBase] = None
    base_yield: Optional[Decimal] = None
    yield_shifts_bps: List[int] = Field(default=[-100, -50, 0, 50, 100])
    coupon_rate_overrides: Optional[List[Decimal]] = None
    elasticity_params: Optional[ElasticityParams] = None


class ScenarioResultItem(BaseModel):
    scenario_name: str
    yield_value: Decimal
    coupon_rate: Decimal
    clean_price: Decimal
    dirty_price: Decimal
    accrued_interest: Decimal
    modified_duration: Decimal
    dv01: Decimal
    convexity: Decimal
    estimated_demand: Optional[float] = None


class ScenarioResponse(BaseModel):
    bond_id: str
    pricing_timestamp: datetime
    scenarios: List[ScenarioResultItem]
    status: str
