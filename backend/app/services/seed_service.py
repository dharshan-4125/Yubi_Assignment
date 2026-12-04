"""Idempotent database seeding from offline sample CSV datasets."""

import csv
from datetime import date
from decimal import Decimal
import logging
from pathlib import Path
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.market_data.provider import OfflineSampleMarketDataProvider
from app.models.entities import BondRecord, MarketDataRecord
from app.repositories.bond_repo import create_bond
from app.schemas.bond import BondCreate

logger = logging.getLogger(__name__)


def _find_datasets_dir() -> Path:
    candidates = [
        Path(__file__).resolve().parents[3] / "datasets",
        Path("/app/datasets"),
        Path("datasets"),
    ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


def seed_initial_data(db: Session) -> None:
    """Seed sample bonds and market data if tables are currently empty."""
    datasets_dir = _find_datasets_dir()

    bond_count = db.scalar(select(func.count(BondRecord.id))) or 0
    bonds_csv = datasets_dir / "sample_bonds.csv"
    if bond_count == 0 and bonds_csv.exists():
        with bonds_csv.open("r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    bond_in = BondCreate(
                        bond_id=row["bond_id"],
                        bond_name=row["bond_name"],
                        issuer=row["issuer"],
                        currency=row["currency"],
                        face_value=Decimal(row["face_value"]),
                        coupon_rate=Decimal(row["coupon_rate"]),
                        coupon_frequency=row["coupon_frequency"],
                        issue_date=date.fromisoformat(row["issue_date"]),
                        settlement_date=date.fromisoformat(row["settlement_date"]),
                        maturity_date=date.fromisoformat(row["maturity_date"]),
                        redemption_value=Decimal(row["redemption_value"]),
                        day_count_convention=row["day_count_convention"],
                        business_day_convention=row["business_day_convention"],
                        holiday_calendar=row["holiday_calendar"],
                        compounding_convention=row["compounding_convention"],
                        market_yield=Decimal(row["market_yield"]),
                        schedule_direction=row["schedule_direction"],
                        end_of_month=row["end_of_month"].lower() == "true",
                    )
                    create_bond(db, bond_in)
                except Exception as exc:
                    logger.warning("Failed to seed bond %s: %s", row.get("bond_id"), exc)

    md_count = db.scalar(select(func.count(MarketDataRecord.id))) or 0
    md_csv = datasets_dir / "sample_market_data.csv"
    if md_count == 0 and md_csv.exists():
        provider = OfflineSampleMarketDataProvider(md_csv)
        for pt in provider.load_initial_snapshots():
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
        db.commit()
