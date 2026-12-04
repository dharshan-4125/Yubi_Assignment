"""High-throughput batch bond pricing engine (sequential, parallel, and vectorized NumPy)."""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import time
from typing import List, Optional, Tuple
import numpy as np

from app.conventions.day_count import year_fraction
from app.conventions.enums import CompoundingConvention, CouponFrequency
from app.core.exceptions import BondForgeError
from app.pricing.engine import compute_accrued_interest, price_bond
from app.pricing.schedule import generate_schedule
from app.schemas.bond import BondBase
from app.schemas.pricing import BatchPricingItem, BatchPricingItemResult


def _price_single_safe(
    bond: Optional[BondBase],
    bond_id_label: str,
    market_yield: Optional[Decimal],
    error_msg: Optional[str] = None,
) -> BatchPricingItemResult:
    if error_msg or bond is None:
        return BatchPricingItemResult(
            bond_id=bond_id_label,
            status="ERROR",
            error=error_msg or "Missing bond specification.",
        )
    try:
        res = price_bond(bond, market_yield=market_yield, use_cache=True)
        return BatchPricingItemResult(
            bond_id=res.bond_id,
            status="OK",
            clean_price=res.clean_price,
            dirty_price=res.dirty_price,
            accrued_interest=res.accrued_interest,
        )
    except BondForgeError as exc:
        return BatchPricingItemResult(
            bond_id=bond.bond_id,
            status="ERROR",
            error=f"{exc.error_code}: {exc.message}",
        )
    except Exception as exc:
        return BatchPricingItemResult(
            bond_id=bond.bond_id,
            status="ERROR",
            error=str(exc),
        )


def _price_vectorized_group(
    resolved_items: List[Tuple[int, BondBase, Decimal]],
) -> List[Tuple[int, BatchPricingItemResult]]:
    """
    Vectorized NumPy float64 pricing for valid bonds.
    Pads cash-flow matrices to max_flows and evaluates DCF in one NumPy pass.
    """
    n = len(resolved_items)
    if n == 0:
        return []

    schedules = []
    accrueds = []
    max_flows = 0
    for _, bond, _ in resolved_items:
        sched, _ = generate_schedule(bond, use_cache=True)
        ai, ex_idx = compute_accrued_interest(bond, sched)
        future_flows = [f for f in sched.flows if f.payment_date > bond.settlement_date]
        schedules.append((bond, future_flows, ex_idx))
        accrueds.append(ai)
        if len(future_flows) > max_flows:
            max_flows = len(future_flows)

    if max_flows == 0:
        return [
            (
                idx,
                BatchPricingItemResult(
                    bond_id=bond.bond_id,
                    status="ERROR",
                    error="PRICING_ERROR: No future cash flows after settlement_date.",
                ),
            )
            for idx, bond, _ in resolved_items
        ]

    cf_mat = np.zeros((n, max_flows), dtype=np.float64)
    t_mat = np.zeros((n, max_flows), dtype=np.float64)
    mask = np.zeros((n, max_flows), dtype=bool)
    yields = np.empty(n, dtype=np.float64)
    m_arr = np.empty(n, dtype=np.float64)
    comp_codes = np.empty(n, dtype=np.int8)  # 0=PERIODIC, 1=ANNUAL, 2=CONTINUOUS

    for row_i, ((_, bond, y), (__, future_flows, ex_idx)) in enumerate(
        zip(resolved_items, schedules)
    ):
        yields[row_i] = float(y)
        m_arr[row_i] = float(bond.coupon_frequency.periods_per_year)
        if bond.compounding_convention == CompoundingConvention.PERIODIC:
            comp_codes[row_i] = 0
        elif bond.compounding_convention == CompoundingConvention.ANNUAL:
            comp_codes[row_i] = 1
        else:
            comp_codes[row_i] = 2

        for col_j, flow in enumerate(future_flows):
            is_ex = ex_idx is not None and flow.period_index == ex_idx
            cf_val = flow.principal_amount if is_ex else flow.total_cash_flow
            t_val = year_fraction(
                start_date=bond.settlement_date,
                end_date=flow.payment_date,
                convention=bond.day_count_convention,
                ref_start=flow.ref_start,
                ref_end=flow.ref_end,
                frequency=bond.coupon_frequency,
                end_of_month=bond.end_of_month,
            )
            cf_mat[row_i, col_j] = float(cf_val)
            t_mat[row_i, col_j] = float(t_val)
            mask[row_i, col_j] = True

    df_mat = np.zeros((n, max_flows), dtype=np.float64)
    p_mask = comp_codes == 0
    a_mask = comp_codes == 1
    c_mask = comp_codes == 2

    if np.any(p_mask):
        base = (1.0 + yields[p_mask, None] / m_arr[p_mask, None])
        df_mat[p_mask] = np.power(base, -m_arr[p_mask, None] * t_mat[p_mask])
    if np.any(a_mask):
        base = (1.0 + yields[a_mask, None])
        df_mat[a_mask] = np.power(base, -t_mat[a_mask])
    if np.any(c_mask):
        df_mat[c_mask] = np.exp(-yields[c_mask, None] * t_mat[c_mask])

    df_mat = np.where(mask, df_mat, 0.0)
    dirty_arr = np.sum(cf_mat * df_mat, axis=1)

    output: List[Tuple[int, BatchPricingItemResult]] = []
    for row_i, (orig_idx, bond, _) in enumerate(resolved_items):
        dirty_dec = Decimal(str(round(float(dirty_arr[row_i]), 10)))
        ai_dec = accrued_dec = accrueds[row_i]
        clean_dec = dirty_dec - ai_dec
        output.append(
            (
                orig_idx,
                BatchPricingItemResult(
                    bond_id=bond.bond_id,
                    status="OK",
                    clean_price=clean_dec,
                    dirty_price=dirty_dec,
                    accrued_interest=accrued_dec,
                ),
            )
        )
    return output


def run_batch_pricing(
    items: List[Tuple[Optional[BondBase], str, Optional[Decimal], Optional[str]]],
    parallel: bool = True,
    use_vectorized: bool = False,
    max_workers: int = 8,
) -> Tuple[List[BatchPricingItemResult], float, str]:
    """
    Execute batch pricing over resolved (bond, bond_id_label, market_yield, error_msg) tuples.
    Returns (results, elapsed_ms, execution_mode).
    """
    t0 = time.perf_counter()
    n = len(items)

    if use_vectorized:
        mode = "vectorized_numpy"
        results: List[Optional[BatchPricingItemResult]] = [None] * n
        valid_group: List[Tuple[int, BondBase, Decimal]] = []
        for idx, (bond, label, y, err) in enumerate(items):
            if err or bond is None:
                results[idx] = _price_single_safe(bond, label, y, err)
                continue
            eff_y = y if y is not None else bond.market_yield
            if eff_y is None:
                results[idx] = _price_single_safe(
                    bond, label, y, "PRICING_ERROR: No market_yield provided."
                )
                continue
            try:
                # Validate compounding domain upfront
                if bond.compounding_convention == CompoundingConvention.PERIODIC:
                    if Decimal("1") + eff_y / Decimal(bond.coupon_frequency.periods_per_year) <= 0:
                        raise ValueError("Yield violates periodic compounding domain.")
                elif bond.compounding_convention == CompoundingConvention.ANNUAL:
                    if Decimal("1") + eff_y <= 0:
                        raise ValueError("Yield violates annual compounding domain.")
                valid_group.append((idx, bond, eff_y))
            except Exception as exc:
                results[idx] = _price_single_safe(bond, label, y, str(exc))

        if valid_group:
            for orig_idx, res in _price_vectorized_group(valid_group):
                results[orig_idx] = res
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return [r for r in results if r is not None], elapsed_ms, mode

    if parallel and n > 1:
        mode = "parallel_threadpool"
        with ThreadPoolExecutor(max_workers=min(max_workers, n)) as pool:
            results_list = list(
                pool.map(lambda args: _price_single_safe(*args), items)
            )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return results_list, elapsed_ms, mode

    mode = "sequential_decimal"
    results_list = [_price_single_safe(*args) for args in items]
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return results_list, elapsed_ms, mode
