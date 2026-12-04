"""Batch pricing benchmark across 1, 100, 1,000, and 10,000 bonds."""

from datetime import date
from decimal import Decimal
import os
import sys
import time
import psutil

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.conventions.enums import (
    BusinessDayConvention,
    CompoundingConvention,
    CouponFrequency,
    DayCountConvention,
    HolidayCalendarType,
)
from app.pricing.batch import run_batch_pricing
from app.pricing.schedule import SCHEDULE_CACHE
from app.schemas.bond import BondBase


def build_dataset(size: int):
    # Mix of 50 distinct bond schedules across `size` pricing requests
    templates = [
        BondBase(
            bond_id=f"TMPL-{k}",
            bond_name=f"Template Bond {k}",
            issuer="Benchmark Issuer",
            currency="USD",
            face_value=Decimal("1000.00"),
            coupon_rate=Decimal("0.04") + Decimal(k % 10) * Decimal("0.0025"),
            coupon_frequency=CouponFrequency.SEMIANNUAL,
            issue_date=date(2024, 5, 15),
            settlement_date=date(2026, 12, 7),
            maturity_date=date(2028 + (k % 10), 5, 15),
            day_count_convention=DayCountConvention.THIRTY_360_US,
            business_day_convention=BusinessDayConvention.FOLLOWING,
            holiday_calendar=HolidayCalendarType.US_SIFMA,
            compounding_convention=CompoundingConvention.PERIODIC,
            market_yield=Decimal("0.045"),
        )
        for k in range(50)
    ]
    return [
        (templates[i % 50], f"ITEM-{i}", Decimal("0.040") + Decimal(i % 50) * Decimal("0.0005"), None)
        for i in range(size)
    ]


def run_suite():
    proc = psutil.Process(os.getpid())
    sizes = [1, 100, 1000, 10000]
    modes = [
        ("sequential_decimal", False, False),
        ("parallel_threadpool", True, False),
        ("vectorized_numpy", False, True),
    ]

    for size in sizes:
        items = build_dataset(size)
        for label, parallel, vec in modes:
            SCHEDULE_CACHE.clear()
            # Warm cache once for realistic steady-state batch
            run_batch_pricing(items[: min(50, size)], parallel=parallel, use_vectorized=vec)
            rss_before = proc.memory_info().rss / (1024 * 1024)
            results, elapsed_ms, mode_name = run_batch_pricing(
                items, parallel=parallel, use_vectorized=vec
            )
            rss_after = proc.memory_info().rss / (1024 * 1024)
            ok = sum(1 for r in results if r.status == "OK")
            tp = (size / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0.0
            print(
                f"size={size:5d} | mode={mode_name:20s} | ok={ok:5d} | "
                f"elapsed={elapsed_ms:8.2f} ms | throughput={tp:10.1f} bonds/s | "
                f"rss={rss_after:.1f} MB (delta {rss_after - rss_before:+.1f} MB)"
            )


if __name__ == "__main__":
    run_suite()
