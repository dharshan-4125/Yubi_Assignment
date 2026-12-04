"""REST API endpoints for BondForge."""

from datetime import datetime, timezone
from decimal import Decimal
import time
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.analytics.elasticity import BondDemandModel
from app.analytics.risk import compute_risk_metrics
from app.core.config import get_settings
from app.core.exceptions import MarketDataError, ValidationError
from app.core.logging import request_id_ctx
from app.market_data.provider import is_record_stale, parse_market_data_csv
from app.models.database import get_db
from app.models.entities import BondRecord, MarketDataRecord, PricingResultRecord
from app.pricing.batch import run_batch_pricing
from app.pricing.engine import price_bond
from app.pricing.schedule import generate_schedule
from app.pricing.ytm_solver import solve_ytm
from app.repositories.bond_repo import (
    create_bond,
    get_bond_by_id,
    list_bonds,
    record_to_bond_schema,
    save_pricing_snapshot,
    save_scenario_results,
)
from app.schemas.bond import BondBase, BondCreate, BondListResponse, BondResponse
from app.schemas.pricing import (
    BatchPricingRequest,
    BatchPricingResponse,
    CashFlowItem,
    CashFlowScheduleRequest,
    CashFlowScheduleResponse,
    ConventionSummary,
    DurationRequest,
    DurationResponse,
    MarketDataImportRequest,
    MarketDataRecordOut,
    PricingRequest,
    PricingResponse,
    ScenarioRequest,
    ScenarioResponse,
    ScenarioResultItem,
    SensitivityPoint,
    SensitivityRequest,
    SensitivityResponse,
    YieldSolveRequest,
    YieldSolveResponse,
)
from app.services.metrics_service import METRICS

router = APIRouter()


def _convention_summary(bond: BondBase) -> ConventionSummary:
    return ConventionSummary(
        day_count_convention=bond.day_count_convention,
        business_day_convention=bond.business_day_convention,
        holiday_calendar=bond.holiday_calendar,
        compounding_convention=bond.compounding_convention,
        coupon_frequency=bond.coupon_frequency,
        price_type=bond.price_type,
    )


def _resolve_bond(
    db: Session,
    bond_id: Optional[str],
    bond_inline: Optional[BondBase],
) -> BondBase:
    if bond_inline is not None:
        return bond_inline
    if bond_id:
        rec = get_bond_by_id(db, bond_id)
        return record_to_bond_schema(rec)
    raise ValidationError("Either 'bond_id' or inline 'bond' specification must be provided.")


@router.get("/health", tags=["System"])
def health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Service and database health check."""
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": get_settings().app_version,
    }


@router.get("/api/v1/metrics", tags=["System"])
def get_metrics(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Live throughput, latency percentiles, cache hit rate, and portfolio summary."""
    snap = METRICS.snapshot()
    total_bonds = db.scalar(select(func.count(BondRecord.id))) or 0
    avg_yield_db = db.scalar(select(func.avg(BondRecord.market_yield)))
    avg_price_db = db.scalar(select(func.avg(PricingResultRecord.clean_price)))
    latest_md_ts = db.scalar(select(func.max(MarketDataRecord.timestamp)))

    snap["portfolio"] = {
        "total_bonds": total_bonds,
        "average_yield": round(float(avg_yield_db), 6) if avg_yield_db is not None else None,
        "average_clean_price": round(float(avg_price_db), 4) if avg_price_db is not None else None,
        "market_data_timestamp": latest_md_ts.isoformat() if latest_md_ts else None,
    }
    return snap


@router.post(
    "/api/v1/bonds",
    response_model=BondResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Bonds"],
)
def create_bond_endpoint(payload: BondCreate, db: Session = Depends(get_db)) -> BondRecord:
    """Create and validate a new bond instrument."""
    return create_bond(db, payload)


@router.get("/api/v1/bonds", response_model=BondListResponse, tags=["Bonds"])
def list_bonds_endpoint(
    issuer: Optional[str] = Query(default=None),
    currency: Optional[str] = Query(default=None),
    min_coupon: Optional[Decimal] = Query(default=None),
    max_coupon: Optional[Decimal] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> BondListResponse:
    """List bonds with filtering and pagination."""
    items, total = list_bonds(
        db=db,
        issuer=issuer,
        currency=currency,
        min_coupon=min_coupon,
        max_coupon=max_coupon,
        search=search,
        limit=limit,
        offset=offset,
    )
    return BondListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/api/v1/bonds/{bond_id}", response_model=BondResponse, tags=["Bonds"])
def get_bond_endpoint(bond_id: str, db: Session = Depends(get_db)) -> BondRecord:
    """Fetch a single bond instrument by bond_id."""
    return get_bond_by_id(db, bond_id)


@router.post("/api/v1/pricing/price", response_model=PricingResponse, tags=["Pricing"])
def price_bond_endpoint(
    payload: PricingRequest,
    db: Session = Depends(get_db),
) -> PricingResponse:
    """Price a bond using DCF valuation and persist an immutable pricing snapshot."""
    t0 = time.perf_counter()
    bond = _resolve_bond(db, payload.bond_id, payload.bond)
    try:
        res = price_bond(bond, market_yield=payload.market_yield, use_cache=payload.use_cache)
    except Exception:
        METRICS.record_pricing((time.perf_counter() - t0) * 1000.0, count=0, errors=1)
        raise

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    METRICS.record_pricing(elapsed_ms, count=1, errors=0)

    conv_sum = _convention_summary(bond)
    diagnostics = {
        "schedule_hash": res.schedule_hash,
        "cache_hit": res.cache_hit,
        "remaining_cash_flows": len(res.priced_flows),
        "elapsed_ms": round(elapsed_ms, 4),
        "request_id": request_id_ctx.get(),
    }
    save_pricing_snapshot(
        db=db,
        request_id=request_id_ctx.get(),
        bond_id=bond.bond_id,
        endpoint="/api/v1/pricing/price",
        input_payload={"market_yield": str(res.market_yield), "use_cache": payload.use_cache},
        market_yield=res.market_yield,
        clean_price=res.clean_price,
        dirty_price=res.dirty_price,
        accrued_interest=res.accrued_interest,
        conventions_snapshot=conv_sum.model_dump(mode="json"),
        status="OK",
        diagnostics=diagnostics,
    )

    return PricingResponse(
        bond_id=res.bond_id,
        pricing_timestamp=datetime.now(timezone.utc),
        input_market_parameters={"market_yield": str(res.market_yield)},
        conventions=conv_sum,
        price=res.price,
        accrued_interest=res.accrued_interest,
        clean_price=res.clean_price,
        dirty_price=res.dirty_price,
        status="OK",
        diagnostics=diagnostics,
    )


@router.post("/api/v1/pricing/yield", response_model=YieldSolveResponse, tags=["Pricing"])
def solve_yield_endpoint(
    payload: YieldSolveRequest,
    db: Session = Depends(get_db),
) -> YieldSolveResponse:
    """Solve Yield-to-Maturity for a target clean or dirty price."""
    t0 = time.perf_counter()
    bond = _resolve_bond(db, payload.bond_id, payload.bond)
    settings = get_settings()
    sol = solve_ytm(
        bond=bond,
        target_price=payload.target_price,
        price_type=payload.price_type,
        initial_guess=payload.initial_guess or 0.05,
        y_min=settings.ytm_min_yield,
        y_max=settings.ytm_max_yield,
        tol=settings.ytm_tolerance,
        max_iter=settings.ytm_max_iterations,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    is_ok = sol.status in ("CONVERGED", "NON_MONOTONIC_WARNING")
    METRICS.record_pricing(elapsed_ms, count=1 if is_ok else 0, errors=0 if is_ok else 1)

    return YieldSolveResponse(
        bond_id=sol.bond_id,
        pricing_timestamp=datetime.now(timezone.utc),
        input_market_parameters={
            "target_price": str(payload.target_price),
            "price_type": payload.price_type.value,
        },
        conventions=_convention_summary(bond),
        ytm=sol.ytm,
        price=sol.price,
        accrued_interest=sol.accrued_interest,
        clean_price=sol.clean_price,
        dirty_price=sol.dirty_price,
        status=sol.status,
        diagnostics={**sol.diagnostics, "elapsed_ms": round(elapsed_ms, 4)},
    )


@router.post("/api/v1/pricing/cashflows", response_model=CashFlowScheduleResponse, tags=["Pricing"])
def cashflows_endpoint(
    payload: CashFlowScheduleRequest,
    db: Session = Depends(get_db),
) -> CashFlowScheduleResponse:
    """Generate and inspect the complete cash-flow schedule with optional discount factors."""
    bond = _resolve_bond(db, payload.bond_id, payload.bond)
    eff_yield = payload.market_yield if payload.market_yield is not None else bond.market_yield

    if eff_yield is not None:
        priced = price_bond(bond, market_yield=eff_yield, use_cache=True)
        priced_map = {pf.flow.period_index: pf for pf in priced.priced_flows}
        sched, cache_hit = generate_schedule(bond, use_cache=True)
        items = []
        for f in sched.flows:
            pf = priced_map.get(f.period_index)
            items.append(
                CashFlowItem(
                    period_index=f.period_index,
                    accrual_start=f.accrual_start,
                    accrual_end=f.accrual_end,
                    payment_date=f.payment_date,
                    accrual_factor=f.accrual_factor,
                    coupon_amount=f.coupon_amount,
                    principal_amount=f.principal_amount,
                    total_cash_flow=f.total_cash_flow,
                    year_fraction_from_settlement=pf.year_fraction_from_settlement if pf else None,
                    discount_factor=pf.discount_factor if pf else None,
                    present_value=pf.present_value if pf else None,
                    is_stub=f.is_stub,
                    is_ex_coupon=pf.is_ex_coupon if pf else False,
                )
            )
        sched_hash = sched.schedule_hash
    else:
        sched, cache_hit = generate_schedule(bond, use_cache=True)
        items = [
            CashFlowItem(
                period_index=f.period_index,
                accrual_start=f.accrual_start,
                accrual_end=f.accrual_end,
                payment_date=f.payment_date,
                accrual_factor=f.accrual_factor,
                coupon_amount=f.coupon_amount,
                principal_amount=f.principal_amount,
                total_cash_flow=f.total_cash_flow,
                is_stub=f.is_stub,
            )
            for f in sched.flows
        ]
        sched_hash = sched.schedule_hash

    return CashFlowScheduleResponse(
        bond_id=bond.bond_id,
        settlement_date=bond.settlement_date,
        conventions=_convention_summary(bond),
        schedule_hash=sched_hash,
        cache_hit=cache_hit,
        cash_flows=items,
    )


@router.post("/api/v1/pricing/duration", response_model=DurationResponse, tags=["Analytics"])
def duration_endpoint(
    payload: DurationRequest,
    db: Session = Depends(get_db),
) -> DurationResponse:
    """Compute Macaulay duration, Modified duration, DV01, convexity, and current yield."""
    t0 = time.perf_counter()
    bond = _resolve_bond(db, payload.bond_id, payload.bond)
    risk = compute_risk_metrics(bond, market_yield=payload.market_yield)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    METRICS.record_pricing(elapsed_ms, count=1, errors=0)

    return DurationResponse(
        bond_id=bond.bond_id,
        pricing_timestamp=datetime.now(timezone.utc),
        input_market_parameters={"market_yield": str(risk.pricing.market_yield)},
        conventions=_convention_summary(bond),
        price=risk.pricing.price,
        accrued_interest=risk.pricing.accrued_interest,
        clean_price=risk.pricing.clean_price,
        dirty_price=risk.pricing.dirty_price,
        current_yield=risk.current_yield,
        macaulay_duration=risk.macaulay_duration,
        modified_duration=risk.modified_duration,
        dv01=risk.dv01,
        convexity=risk.convexity,
        status="OK",
        diagnostics={**risk.diagnostics, "elapsed_ms": round(elapsed_ms, 4)},
    )


@router.post("/api/v1/pricing/sensitivity", response_model=SensitivityResponse, tags=["Analytics"])
def sensitivity_endpoint(
    payload: SensitivityRequest,
    db: Session = Depends(get_db),
) -> SensitivityResponse:
    """Compute price-yield sensitivity profile and optional demand elasticity."""
    bond = _resolve_bond(db, payload.bond_id, payload.bond)
    base_res = price_bond(bond, market_yield=payload.base_yield, use_cache=True)
    base_y = base_res.market_yield
    base_clean = base_res.clean_price

    demand_model: Optional[BondDemandModel] = None
    if payload.elasticity_params is not None:
        ep = payload.elasticity_params
        ref_p = ep.reference_price or float(base_clean)
        demand_model = BondDemandModel(
            baseline_demand=ep.baseline_demand,
            reference_price=ref_p,
            elasticity=ep.elasticity,
            base_yield=float(base_y),
            yield_sensitivity=ep.yield_sensitivity,
            spread_bps=ep.spread_bps,
            spread_sensitivity=ep.spread_sensitivity,
        )

    points: List[SensitivityPoint] = []
    for shift_bps in payload.shift_bps_list:
        shifted_y = base_y + Decimal(shift_bps) / Decimal("10000")
        shifted_res = price_bond(bond, market_yield=shifted_y, use_cache=True)
        pct_change = (
            ((shifted_res.clean_price - base_clean) / base_clean) * Decimal("100")
            if base_clean != Decimal("0")
            else Decimal("0")
        )
        est_q = None
        pt_eps = None
        if demand_model is not None and shifted_res.clean_price > Decimal("0"):
            el = demand_model.evaluate(float(shifted_res.clean_price), float(shifted_y))
            est_q = round(el.estimated_demand, 4)
            pt_eps = round(el.numerical_elasticity, 6)

        points.append(
            SensitivityPoint(
                shift_bps=shift_bps,
                yield_value=shifted_y,
                clean_price=shifted_res.clean_price,
                dirty_price=shifted_res.dirty_price,
                price_change_pct=pct_change,
                estimated_demand=est_q,
                point_elasticity=pt_eps,
            )
        )

    diagnostics: Dict[str, Any] = {"shift_count": len(points)}
    if demand_model is not None:
        diagnostics["elasticity_model"] = BondDemandModel.assumptions_and_limitations()

    return SensitivityResponse(
        bond_id=bond.bond_id,
        pricing_timestamp=datetime.now(timezone.utc),
        input_market_parameters={"base_yield": str(base_y)},
        conventions=_convention_summary(bond),
        price=base_res.price,
        accrued_interest=base_res.accrued_interest,
        clean_price=base_res.clean_price,
        dirty_price=base_res.dirty_price,
        points=points,
        status="OK",
        diagnostics=diagnostics,
    )


@router.post("/api/v1/pricing/batch", response_model=BatchPricingResponse, tags=["Pricing"])
def batch_pricing_endpoint(
    payload: BatchPricingRequest,
    db: Session = Depends(get_db),
) -> BatchPricingResponse:
    """High-throughput batch pricing with per-item error isolation."""
    settings = get_settings()
    if len(payload.items) > settings.max_batch_size:
        raise ValidationError(
            f"Batch size {len(payload.items)} exceeds maximum {settings.max_batch_size}."
        )

    # Pre-fetch referenced bond_ids in a single DB query
    ref_ids = {item.bond_id for item in payload.items if item.bond is None and item.bond_id}
    db_bonds: Dict[str, BondBase] = {}
    if ref_ids:
        recs = db.scalars(select(BondRecord).where(BondRecord.bond_id.in_(ref_ids)))
        for rec in recs:
            db_bonds[rec.bond_id] = record_to_bond_schema(rec)

    resolved: List[Tuple[Optional[BondBase], str, Optional[Decimal], Optional[str]]] = []
    for idx, item in enumerate(payload.items):
        if item.bond is not None:
            resolved.append((item.bond, item.bond.bond_id, item.market_yield, None))
        elif item.bond_id:
            found = db_bonds.get(item.bond_id)
            if found is None:
                resolved.append(
                    (None, item.bond_id, item.market_yield, f"NOT_FOUND: Bond '{item.bond_id}' not found.")
                )
            else:
                resolved.append((found, found.bond_id, item.market_yield, None))
        else:
            resolved.append(
                (None, f"item_{idx}", item.market_yield, "VALIDATION_ERROR: Missing bond_id or bond.")
            )

    results, elapsed_ms, mode = run_batch_pricing(
        resolved,
        parallel=payload.parallel,
        use_vectorized=payload.use_vectorized,
    )
    succeeded = sum(1 for r in results if r.status == "OK")
    failed = len(results) - succeeded
    throughput = (len(results) / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0.0

    METRICS.record_pricing(elapsed_ms, count=succeeded, errors=failed)
    METRICS.record_batch_throughput(throughput)

    return BatchPricingResponse(
        total_items=len(results),
        succeeded=succeeded,
        failed=failed,
        elapsed_ms=round(elapsed_ms, 4),
        throughput_bonds_per_sec=round(throughput, 2),
        execution_mode=mode,
        results=results,
    )


@router.post("/api/v1/market-data/import", tags=["Market Data"])
def import_market_data_json(
    payload: MarketDataImportRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Import market data snapshots from JSON with duplicate and stale detection."""
    settings = get_settings()
    inserted = 0
    duplicates = 0
    stale_count = 0

    for pt in payload.records:
        ts_utc = pt.timestamp if pt.timestamp.tzinfo else pt.timestamp.replace(tzinfo=timezone.utc)
        exists = db.scalar(
            select(MarketDataRecord.id).where(
                MarketDataRecord.instrument_id == pt.instrument_id,
                MarketDataRecord.timestamp == ts_utc,
                MarketDataRecord.source == pt.source.upper(),
            )
        )
        if exists is not None:
            duplicates += 1
            continue

        if is_record_stale(ts_utc, settings.market_data_stale_minutes):
            stale_count += 1

        db.add(
            MarketDataRecord(
                instrument_id=pt.instrument_id,
                curve_name=pt.curve_name.upper(),
                tenor_years=pt.tenor_years,
                currency=pt.currency.upper(),
                yield_value=pt.yield_value,
                reference_rate=pt.reference_rate,
                bid_price=pt.bid_price,
                ask_price=pt.ask_price,
                timestamp=ts_utc,
                source=pt.source.upper(),
            )
        )
        inserted += 1

    db.commit()
    return {
        "status": "OK",
        "inserted": inserted,
        "duplicates_skipped": duplicates,
        "stale_detected": stale_count,
    }


@router.post("/api/v1/market-data/import-csv", tags=["Market Data"])
async def import_market_data_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Import market data snapshots from an uploaded CSV file."""
    settings = get_settings()
    raw = await file.read()
    records, warnings = parse_market_data_csv(raw, max_bytes=settings.max_csv_upload_bytes)
    if not records and warnings:
        raise MarketDataError("No valid records found in CSV.", details={"errors": warnings[:20]})

    inserted = 0
    duplicates = 0
    stale_count = 0
    for pt in records:
        exists = db.scalar(
            select(MarketDataRecord.id).where(
                MarketDataRecord.instrument_id == pt.instrument_id,
                MarketDataRecord.timestamp == pt.timestamp,
                MarketDataRecord.source == pt.source,
            )
        )
        if exists is not None:
            duplicates += 1
            continue
        if is_record_stale(pt.timestamp, settings.market_data_stale_minutes):
            stale_count += 1
        db.add(
            MarketDataRecord(
                instrument_id=pt.instrument_id,
                curve_name=pt.curve_name,
                tenor_years=pt.tenor_years,
                currency=pt.currency,
                yield_value=pt.yield_value,
                reference_rate=pt.reference_rate,
                bid_price=pt.bid_price,
                ask_price=pt.ask_price,
                timestamp=pt.timestamp,
                source=pt.source,
            )
        )
        inserted += 1
    db.commit()
    return {
        "status": "OK",
        "inserted": inserted,
        "duplicates_skipped": duplicates,
        "stale_detected": stale_count,
        "warnings": warnings[:20],
    }


@router.get("/api/v1/market-data", tags=["Market Data"])
def list_market_data(
    curve_name: Optional[str] = Query(default=None),
    currency: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Query market data snapshots and yield curve points with stale-data flagging."""
    settings = get_settings()
    stmt = select(MarketDataRecord)
    if curve_name:
        stmt = stmt.where(MarketDataRecord.curve_name == curve_name.upper())
    if currency:
        stmt = stmt.where(MarketDataRecord.currency == currency.upper())
    rows = list(db.scalars(stmt.order_by(MarketDataRecord.tenor_years, MarketDataRecord.instrument_id).limit(limit)))

    items = [
        MarketDataRecordOut(
            id=r.id,
            instrument_id=r.instrument_id,
            curve_name=r.curve_name,
            tenor_years=r.tenor_years,
            currency=r.currency,
            yield_value=r.yield_value,
            reference_rate=r.reference_rate,
            bid_price=r.bid_price,
            ask_price=r.ask_price,
            timestamp=r.timestamp,
            source=r.source,
            is_stale=is_record_stale(r.timestamp, settings.market_data_stale_minutes),
        )
        for r in rows
    ]
    return {
        "mode": settings.market_data_mode,
        "stale_threshold_minutes": settings.market_data_stale_minutes,
        "total": len(items),
        "items": items,
    }


@router.post("/api/v1/scenarios", response_model=ScenarioResponse, tags=["Analytics"])
def run_scenarios_endpoint(
    payload: ScenarioRequest,
    db: Session = Depends(get_db),
) -> ScenarioResponse:
    """Run multi-scenario yield, coupon, and demand-elasticity stress tests."""
    bond = _resolve_bond(db, payload.bond_id, payload.bond)
    base_y = payload.base_yield if payload.base_yield is not None else bond.market_yield
    if base_y is None:
        base_y = Decimal("0.05")

    base_res = price_bond(bond, market_yield=base_y, use_cache=True)
    coupons = payload.coupon_rate_overrides or [bond.coupon_rate]

    demand_model: Optional[BondDemandModel] = None
    if payload.elasticity_params is not None:
        ep = payload.elasticity_params
        demand_model = BondDemandModel(
            baseline_demand=ep.baseline_demand,
            reference_price=ep.reference_price or float(base_res.clean_price),
            elasticity=ep.elasticity,
            base_yield=float(base_y),
            yield_sensitivity=ep.yield_sensitivity,
            spread_bps=ep.spread_bps,
            spread_sensitivity=ep.spread_sensitivity,
        )

    scenarios_out: List[ScenarioResultItem] = []
    persist_rows: List[Dict[str, Any]] = []

    for c_rate in coupons:
        mod_bond = bond.model_copy(update={"coupon_rate": c_rate})
        for shift in payload.yield_shifts_bps:
            y_val = base_y + Decimal(shift) / Decimal("10000")
            risk = compute_risk_metrics(mod_bond, market_yield=y_val)
            est_q = None
            if demand_model is not None and risk.pricing.clean_price > Decimal("0"):
                est_q = round(demand_model.demand(float(risk.pricing.clean_price), float(y_val)), 4)

            name = f"Coupon {float(c_rate)*100:.2f}% | Yield {shift:+d} bps"
            item = ScenarioResultItem(
                scenario_name=name,
                yield_value=y_val,
                coupon_rate=c_rate,
                clean_price=risk.pricing.clean_price,
                dirty_price=risk.pricing.dirty_price,
                accrued_interest=risk.pricing.accrued_interest,
                modified_duration=risk.modified_duration,
                dv01=risk.dv01,
                convexity=risk.convexity,
                estimated_demand=est_q,
            )
            scenarios_out.append(item)
            persist_rows.append(
                {
                    "scenario_name": name,
                    "yield_value": y_val,
                    "clean_price": risk.pricing.clean_price,
                    "dirty_price": risk.pricing.dirty_price,
                    "modified_duration": risk.modified_duration,
                    "dv01": risk.dv01,
                    "convexity": risk.convexity,
                    "estimated_demand": est_q,
                }
            )

    save_scenario_results(db, bond.bond_id, persist_rows)
    return ScenarioResponse(
        bond_id=bond.bond_id,
        pricing_timestamp=datetime.now(timezone.utc),
        scenarios=scenarios_out,
        status="OK",
    )
