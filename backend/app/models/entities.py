"""PostgreSQL-ready SQLAlchemy ORM schema separating mutable bonds from immutable snapshots."""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BondConventionRecord(Base):
    __tablename__ = "bond_conventions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    convention_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1.0")
    day_count_convention: Mapped[str] = mapped_column(String(32), nullable=False)
    business_day_convention: Mapped[str] = mapped_column(String(32), nullable=False)
    holiday_calendar: Mapped[str] = mapped_column(String(32), nullable=False)
    compounding_convention: Mapped[str] = mapped_column(String(32), nullable=False)
    price_type: Mapped[str] = mapped_column(String(16), nullable=False)
    schedule_direction: Mapped[str] = mapped_column(String(16), nullable=False)
    stub_type: Mapped[str] = mapped_column(String(16), nullable=False)
    end_of_month: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    settlement_lag: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    ex_coupon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class BondRecord(Base):
    __tablename__ = "bonds"
    __table_args__ = (
        UniqueConstraint("bond_id", name="uq_bonds_bond_id"),
        Index("ix_bonds_issuer_currency", "issuer", "currency"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bond_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    bond_name: Mapped[str] = mapped_column(String(160), nullable=False)
    issuer: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    face_value: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    coupon_rate: Mapped[Decimal] = mapped_column(Numeric(12, 8), nullable=False)
    coupon_frequency: Mapped[str] = mapped_column(String(16), nullable=False)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    settlement_date: Mapped[date] = mapped_column(Date, nullable=False)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    redemption_value: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)

    day_count_convention: Mapped[str] = mapped_column(String(32), nullable=False)
    business_day_convention: Mapped[str] = mapped_column(String(32), nullable=False)
    holiday_calendar: Mapped[str] = mapped_column(String(32), nullable=False)
    compounding_convention: Mapped[str] = mapped_column(String(32), nullable=False)
    price_type: Mapped[str] = mapped_column(String(16), nullable=False)
    schedule_direction: Mapped[str] = mapped_column(String(16), nullable=False)
    stub_type: Mapped[str] = mapped_column(String(16), nullable=False)
    end_of_month: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    settlement_lag: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    ex_coupon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    market_yield: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 8), nullable=True)

    call_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    call_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    put_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    put_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    option_pricing_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    convention_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("bond_conventions.id"), nullable=True
    )
    convention_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1.0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    convention: Mapped[Optional[BondConventionRecord]] = relationship()


class CashFlowScheduleRecord(Base):
    __tablename__ = "cash_flow_schedules"
    __table_args__ = (
        UniqueConstraint("schedule_hash", name="uq_schedule_hash"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    schedule_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    bond_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    flows_json: Mapped[list] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class MarketDataRecord(Base):
    __tablename__ = "market_data"
    __table_args__ = (
        UniqueConstraint(
            "instrument_id", "timestamp", "source", name="uq_market_data_inst_ts_src"
        ),
        Index("ix_market_data_curve_tenor", "curve_name", "tenor_years"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    curve_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    tenor_years: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    yield_value: Mapped[Decimal] = mapped_column(Numeric(12, 8), nullable=False)
    reference_rate: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    bid_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    ask_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class YieldCurveRecord(Base):
    __tablename__ = "yield_curves"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    curve_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    points_json: Mapped[list] = mapped_column(JSON, nullable=False)


class PricingRequestRecord(Base):
    __tablename__ = "pricing_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    bond_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    endpoint: Mapped[str] = mapped_column(String(64), nullable=False)
    input_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class PricingResultRecord(Base):
    __tablename__ = "pricing_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    bond_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    pricing_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    market_yield: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 8), nullable=True)
    clean_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    dirty_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    accrued_interest: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    conventions_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    diagnostics: Mapped[dict] = mapped_column(JSON, nullable=False)


class ScenarioResultRecord(Base):
    __tablename__ = "scenario_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bond_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    scenario_name: Mapped[str] = mapped_column(String(128), nullable=False)
    yield_value: Mapped[Decimal] = mapped_column(Numeric(12, 8), nullable=False)
    clean_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    dirty_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    modified_duration: Mapped[Decimal] = mapped_column(Numeric(14, 8), nullable=False)
    dv01: Mapped[Decimal] = mapped_column(Numeric(14, 8), nullable=False)
    convexity: Mapped[Decimal] = mapped_column(Numeric(14, 8), nullable=False)
    estimated_demand: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class BenchmarkRecord(Base):
    __tablename__ = "benchmark_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    dataset_size: Mapped[int] = mapped_column(Integer, nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(64), nullable=False)
    throughput_bps: Mapped[float] = mapped_column(Float, nullable=False)
    avg_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    p95_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    p99_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
