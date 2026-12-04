"""Single-instrument pricing & schedule cache benchmark."""

from datetime import date
from decimal import Decimal
import os
import platform
import sys
import time
import numpy as np
import psutil

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.conventions.enums import (
    BusinessDayConvention,
    CompoundingConvention,
    CouponFrequency,
    DayCountConvention,
    HolidayCalendarType,
)
from app.pricing.engine import price_bond
from app.pricing.schedule import SCHEDULE_CACHE
from app.schemas.bond import BondBase


def make_sample_bond(idx: int = 0) -> BondBase:
    return BondBase(
        bond_id=f"BENCH-{idx}",
        bond_name="Benchmark 10Y Bond",
        issuer="Benchmark Corp",
        currency="USD",
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.0450"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 5, 15),
        settlement_date=date(2026, 12, 7),
        maturity_date=date(2034, 5, 15),
        day_count_convention=DayCountConvention.THIRTY_360_US,
        business_day_convention=BusinessDayConvention.FOLLOWING,
        holiday_calendar=HolidayCalendarType.US_SIFMA,
        compounding_convention=CompoundingConvention.PERIODIC,
        market_yield=Decimal("0.0475"),
    )


def run_single_benchmark(iterations: int = 500, use_cache: bool = True) -> dict:
    SCHEDULE_CACHE.clear()
    bond = make_sample_bond()
    # Warmup
    price_bond(bond, use_cache=use_cache)

    latencies = []
    for i in range(iterations):
        y = Decimal("0.0400") + Decimal(i % 100) * Decimal("0.0001")
        t0 = time.perf_counter()
        price_bond(bond, market_yield=y, use_cache=use_cache)
        latencies.append((time.perf_counter() - t0) * 1000.0)

    arr = np.array(latencies)
    total_s = float(np.sum(arr)) / 1000.0
    return {
        "mode": "cached" if use_cache else "uncached",
        "iterations": iterations,
        "throughput_bps": round(iterations / total_s, 2),
        "avg_ms": round(float(np.mean(arr)), 4),
        "p50_ms": round(float(np.percentile(arr, 50)), 4),
        "p95_ms": round(float(np.percentile(arr, 95)), 4),
        "p99_ms": round(float(np.percentile(arr, 99)), 4),
    }


if __name__ == "__main__":
    proc = psutil.Process(os.getpid())
    print(f"Python: {sys.version.split()[0]} | Platform: {platform.platform()}")
    print(f"CPU Count (logical): {os.cpu_count()}")
    rss_before = proc.memory_info().rss / (1024 * 1024)
    print("Uncached:", run_single_benchmark(500, use_cache=False))
    print("Cached:  ", run_single_benchmark(500, use_cache=True))
    rss_after = proc.memory_info().rss / (1024 * 1024)
    print(f"Memory RSS: {rss_before:.1f} MB -> {rss_after:.1f} MB")
