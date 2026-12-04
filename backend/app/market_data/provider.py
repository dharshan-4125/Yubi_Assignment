"""Market data provider abstraction, CSV/JSON ingestion, and stale/duplicate checks."""

from abc import ABC, abstractmethod
import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import io
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.core.exceptions import MarketDataError
from app.schemas.pricing import MarketDataPointIn


def _parse_iso_utc(raw: str) -> datetime:
    cleaned = raw.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_market_data_csv(
    csv_bytes: bytes,
    max_bytes: int = 5 * 1024 * 1024,
) -> Tuple[List[MarketDataPointIn], List[str]]:
    """
    Safely parse and validate CSV market data.
    Returns (valid_records, row_warnings_or_errors).
    """
    if len(csv_bytes) > max_bytes:
        raise MarketDataError(
            f"CSV payload exceeds maximum allowed size ({max_bytes} bytes)."
        )

    try:
        text = csv_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise MarketDataError("CSV file must be valid UTF-8.") from exc

    reader = csv.DictReader(io.StringIO(text))
    required_cols = {"instrument_id", "currency", "yield_value", "timestamp"}
    if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
        raise MarketDataError(
            f"CSV missing required columns: {sorted(required_cols)}",
            details={"found_columns": reader.fieldnames},
        )

    records: List[MarketDataPointIn] = []
    errors: List[str] = []
    seen_keys: set[Tuple[str, datetime, str]] = set()

    for line_no, row in enumerate(reader, start=2):
        try:
            inst_id = (row.get("instrument_id") or "").strip()
            if not inst_id:
                raise ValueError("Missing instrument_id")
            currency = (row.get("currency") or "USD").strip().upper()
            if len(currency) != 3 or not currency.isalpha():
                raise ValueError(f"Invalid currency '{currency}'")

            raw_yield = (row.get("yield_value") or "").strip()
            if not raw_yield:
                raise ValueError("Missing yield_value")
            y_val = Decimal(raw_yield)
            if y_val <= Decimal("-0.5") or y_val > Decimal("2.0"):
                raise ValueError(f"yield_value {y_val} out of bounds (-0.5, 2.0]")

            ts = _parse_iso_utc(row.get("timestamp") or "")
            source = (row.get("source") or "CSV_IMPORT").strip().upper()

            dedup_key = (inst_id, ts, source)
            if dedup_key in seen_keys:
                errors.append(f"Line {line_no}: Duplicate record skipped for {inst_id} at {ts.isoformat()}")
                continue
            seen_keys.add(dedup_key)

            tenor_raw = (row.get("tenor_years") or "").strip()
            tenor = float(tenor_raw) if tenor_raw else None

            bid_raw = (row.get("bid_price") or "").strip()
            ask_raw = (row.get("ask_price") or "").strip()
            bid = Decimal(bid_raw) if bid_raw else None
            ask = Decimal(ask_raw) if ask_raw else None
            if bid is not None and ask is not None and bid > ask:
                raise ValueError(f"bid_price ({bid}) exceeds ask_price ({ask})")

            records.append(
                MarketDataPointIn(
                    instrument_id=inst_id,
                    curve_name=(row.get("curve_name") or "DEFAULT").strip().upper(),
                    tenor_years=tenor,
                    currency=currency,
                    yield_value=y_val,
                    reference_rate=(row.get("reference_rate") or "").strip() or None,
                    bid_price=bid,
                    ask_price=ask,
                    timestamp=ts,
                    source=source,
                )
            )
        except (ValueError, InvalidOperation) as exc:
            errors.append(f"Line {line_no}: {exc}")

    return records, errors


def is_record_stale(timestamp: datetime, stale_minutes: int, now: Optional[datetime] = None) -> bool:
    """Detect whether a market data snapshot is older than stale_minutes."""
    ref_now = now or datetime.now(timezone.utc)
    ts_utc = timestamp if timestamp.tzinfo else timestamp.replace(tzinfo=timezone.utc)
    age_minutes = (ref_now - ts_utc).total_seconds() / 60.0
    return age_minutes > stale_minutes


class MarketDataProvider(ABC):
    """Abstract market data provider interface."""

    @abstractmethod
    def load_initial_snapshots(self) -> List[MarketDataPointIn]:
        """Load baseline market data snapshots."""


class OfflineSampleMarketDataProvider(MarketDataProvider):
    """Offline sample market data provider backed by datasets/sample_market_data.csv."""

    def __init__(self, csv_path: Path) -> None:
        self.csv_path = csv_path

    def load_initial_snapshots(self) -> List[MarketDataPointIn]:
        if not self.csv_path.exists():
            return []
        records, _ = parse_market_data_csv(self.csv_path.read_bytes())
        return records
