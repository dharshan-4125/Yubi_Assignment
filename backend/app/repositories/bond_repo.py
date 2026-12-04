"""Database repository for bonds, market data, pricing snapshots, and scenarios."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import DuplicateInstrumentError, NotFoundError
from app.models.entities import (
    BondConventionRecord,
    BondRecord,
    MarketDataRecord,
    PricingRequestRecord,
    PricingResultRecord,
    ScenarioResultRecord,
)
from app.schemas.bond import BondBase, BondCreate


def record_to_bond_schema(rec: BondRecord) -> BondBase:
    """Convert ORM BondRecord to BondBase domain schema."""
    return BondBase(
        bond_id=rec.bond_id,
        bond_name=rec.bond_name,
        issuer=rec.issuer,
        currency=rec.currency,
        face_value=rec.face_value,
        coupon_rate=rec.coupon_rate,
        coupon_frequency=rec.coupon_frequency,
        issue_date=rec.issue_date,
        settlement_date=rec.settlement_date,
        maturity_date=rec.maturity_date,
        redemption_value=rec.redemption_value,
        day_count_convention=rec.day_count_convention,
        business_day_convention=rec.business_day_convention,
        holiday_calendar=rec.holiday_calendar,
        compounding_convention=rec.compounding_convention,
        price_type=rec.price_type,
        schedule_direction=rec.schedule_direction,
        stub_type=rec.stub_type,
        end_of_month=rec.end_of_month,
        settlement_lag=rec.settlement_lag,
        ex_coupon_days=rec.ex_coupon_days,
        market_yield=rec.market_yield,
        call_date=rec.call_date,
        call_price=rec.call_price,
        put_date=rec.put_date,
        put_price=rec.put_price,
        option_pricing_enabled=rec.option_pricing_enabled,
    )


def create_bond(db: Session, payload: BondCreate) -> BondRecord:
    existing = db.scalar(select(BondRecord).where(BondRecord.bond_id == payload.bond_id))
    if existing is not None:
        raise DuplicateInstrumentError(
            f"Bond with bond_id '{payload.bond_id}' already exists.",
            details={"bond_id": payload.bond_id},
        )

    conv = BondConventionRecord(
        convention_version="v1.0",
        day_count_convention=payload.day_count_convention.value,
        business_day_convention=payload.business_day_convention.value,
        holiday_calendar=payload.holiday_calendar.value,
        compounding_convention=payload.compounding_convention.value,
        price_type=payload.price_type.value,
        schedule_direction=payload.schedule_direction.value,
        stub_type=payload.stub_type.value,
        end_of_month=payload.end_of_month,
        settlement_lag=payload.settlement_lag,
        ex_coupon_days=payload.ex_coupon_days,
    )
    db.add(conv)
    db.flush()

    rec = BondRecord(
        bond_id=payload.bond_id,
        bond_name=payload.bond_name,
        issuer=payload.issuer,
        currency=payload.currency,
        face_value=payload.face_value,
        coupon_rate=payload.coupon_rate,
        coupon_frequency=payload.coupon_frequency.value,
        issue_date=payload.issue_date,
        settlement_date=payload.settlement_date,
        maturity_date=payload.maturity_date,
        redemption_value=payload.redemption_value or payload.face_value,
        day_count_convention=payload.day_count_convention.value,
        business_day_convention=payload.business_day_convention.value,
        holiday_calendar=payload.holiday_calendar.value,
        compounding_convention=payload.compounding_convention.value,
        price_type=payload.price_type.value,
        schedule_direction=payload.schedule_direction.value,
        stub_type=payload.stub_type.value,
        end_of_month=payload.end_of_month,
        settlement_lag=payload.settlement_lag,
        ex_coupon_days=payload.ex_coupon_days,
        market_yield=payload.market_yield,
        call_date=payload.call_date,
        call_price=payload.call_price,
        put_date=payload.put_date,
        put_price=payload.put_price,
        option_pricing_enabled=payload.option_pricing_enabled,
        convention_id=conv.id,
        convention_version="v1.0",
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def get_bond_by_id(db: Session, bond_id: str) -> BondRecord:
    rec = db.scalar(select(BondRecord).where(BondRecord.bond_id == bond_id))
    if rec is None:
        raise NotFoundError(f"Bond '{bond_id}' not found.", details={"bond_id": bond_id})
    return rec


def list_bonds(
    db: Session,
    issuer: Optional[str] = None,
    currency: Optional[str] = None,
    min_coupon: Optional[Decimal] = None,
    max_coupon: Optional[Decimal] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[BondRecord], int]:
    stmt = select(BondRecord)
    count_stmt = select(func.count(BondRecord.id))

    if issuer:
        stmt = stmt.where(BondRecord.issuer.ilike(f"%{issuer}%"))
        count_stmt = count_stmt.where(BondRecord.issuer.ilike(f"%{issuer}%"))
    if currency:
        stmt = stmt.where(BondRecord.currency == currency.upper())
        count_stmt = count_stmt.where(BondRecord.currency == currency.upper())
    if min_coupon is not None:
        stmt = stmt.where(BondRecord.coupon_rate >= min_coupon)
        count_stmt = count_stmt.where(BondRecord.coupon_rate >= min_coupon)
    if max_coupon is not None:
        stmt = stmt.where(BondRecord.coupon_rate <= max_coupon)
        count_stmt = count_stmt.where(BondRecord.coupon_rate <= max_coupon)
    if search:
        pattern = f"%{search}%"
        cond = (
            BondRecord.bond_id.ilike(pattern)
            | BondRecord.bond_name.ilike(pattern)
            | BondRecord.issuer.ilike(pattern)
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = db.scalar(count_stmt) or 0
    items = list(db.scalars(stmt.order_by(BondRecord.bond_id).offset(offset).limit(limit)))
    return items, total


def save_pricing_snapshot(
    db: Session,
    request_id: str,
    bond_id: str,
    endpoint: str,
    input_payload: Dict[str, Any],
    market_yield: Optional[Decimal],
    clean_price: Decimal,
    dirty_price: Decimal,
    accrued_interest: Decimal,
    conventions_snapshot: Dict[str, Any],
    status: str,
    diagnostics: Dict[str, Any],
) -> None:
    req_rec = PricingRequestRecord(
        request_id=request_id,
        bond_id=bond_id,
        endpoint=endpoint,
        input_payload=input_payload,
    )
    res_rec = PricingResultRecord(
        request_id=request_id,
        bond_id=bond_id,
        pricing_timestamp=datetime.now(timezone.utc),
        market_yield=market_yield,
        clean_price=clean_price,
        dirty_price=dirty_price,
        accrued_interest=accrued_interest,
        conventions_snapshot=conventions_snapshot,
        status=status,
        diagnostics=diagnostics,
    )
    db.add(req_rec)
    db.add(res_rec)
    db.commit()


def save_scenario_results(
    db: Session,
    bond_id: str,
    scenarios: List[Dict[str, Any]],
) -> None:
    for s in scenarios:
        db.add(
            ScenarioResultRecord(
                bond_id=bond_id,
                scenario_name=s["scenario_name"],
                yield_value=s["yield_value"],
                clean_price=s["clean_price"],
                dirty_price=s["dirty_price"],
                modified_duration=s["modified_duration"],
                dv01=s["dv01"],
                convexity=s["convexity"],
                estimated_demand=s.get("estimated_demand"),
            )
        )
    db.commit()
