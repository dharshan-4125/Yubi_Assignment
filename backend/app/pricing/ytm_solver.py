"""Safeguarded Newton-Raphson & Brent YTM solver with explicit diagnostics."""

from dataclasses import dataclass
from decimal import Decimal
import math
from typing import Any, Dict, List, Optional, Tuple

from app.conventions.day_count import year_fraction
from app.conventions.enums import CompoundingConvention, PriceType
from app.pricing.engine import compute_accrued_interest, price_bond
from app.pricing.schedule import generate_schedule
from app.schemas.bond import BondBase


@dataclass(frozen=True)
class YTMSolveResult:
    bond_id: str
    ytm: Optional[Decimal]
    status: str
    dirty_price: Decimal
    clean_price: Decimal
    accrued_interest: Decimal
    price: Decimal
    diagnostics: Dict[str, Any]


def _eval_pv_and_deriv(
    cfs: List[float],
    ts: List[float],
    y: float,
    compounding: CompoundingConvention,
    m: float,
) -> Tuple[float, float]:
    """Evaluate dirty price and analytical dP/dy at yield y."""
    pv = 0.0
    dpv = 0.0
    if compounding == CompoundingConvention.PERIODIC:
        base = 1.0 + y / m
        if base <= 1e-12:
            raise ValueError("Yield outside periodic compounding domain.")
        for cf, t in zip(cfs, ts):
            df = base ** (-m * t)
            pv += cf * df
            dpv += -t * cf * (df / base)
    elif compounding == CompoundingConvention.ANNUAL:
        base = 1.0 + y
        if base <= 1e-12:
            raise ValueError("Yield outside annual compounding domain.")
        for cf, t in zip(cfs, ts):
            df = base ** (-t)
            pv += cf * df
            dpv += -t * cf * (df / base)
    else:  # CONTINUOUS
        for cf, t in zip(cfs, ts):
            df = math.exp(-y * t)
            pv += cf * df
            dpv += -t * cf * df
    return pv, dpv


def _brent_root(
    f,
    a: float,
    b: float,
    tol: float = 1e-12,
    max_iter: int = 100,
) -> Tuple[Optional[float], int, bool]:
    """Brent's root-finding method on bracket [a, b]."""
    fa = f(a)
    fb = f(b)
    if fa * fb > 0:
        return None, 0, False
    if abs(fa) < tol:
        return a, 0, True
    if abs(fb) < tol:
        return b, 0, True

    c, fc = a, fa
    d = b - a
    e = d
    for it in range(1, max_iter + 1):
        if fb * fc > 0:
            c, fc = a, fa
            d = b - a
            e = d
        if abs(fc) < abs(fb):
            a, b, c = b, c, b
            fa, fb, fc = fb, fc, fb

        tol1 = 2.0 * 2.220446049250313e-16 * abs(b) + 0.5 * tol
        xm = 0.5 * (c - b)
        if abs(xm) <= tol1 or abs(fb) <= tol:
            return b, it, True

        if abs(e) >= tol1 and abs(fa) > abs(fb):
            s = fb / fa
            if a == c:
                p = 2.0 * xm * s
                q = 1.0 - s
            else:
                q = fa / fc
                r = fb / fc
                p = s * (2.0 * xm * q * (q - r) - (b - a) * (r - 1.0))
                q = (q - 1.0) * (r - 1.0) * (s - 1.0)
            if p > 0:
                q = -q
            p = abs(p)
            min1 = 3.0 * xm * q - abs(tol1 * q)
            min2 = abs(e * q)
            if 2.0 * p < (min1 if min1 < min2 else min2):
                e = d
                d = p / q
            else:
                d = xm
                e = d
        else:
            d = xm
            e = d
        a, fa = b, fb
        b += d if abs(d) > tol1 else (tol1 if xm >= 0 else -tol1)
        fb = f(b)
    return b, max_iter, False


def solve_ytm(
    bond: BondBase,
    target_price: Decimal,
    price_type: PriceType = PriceType.CLEAN,
    initial_guess: float = 0.05,
    y_min: float = -0.50,
    y_max: float = 2.00,
    tol: float = 1e-12,
    max_iter: int = 100,
) -> YTMSolveResult:
    """
    Solve for Yield-to-Maturity using safeguarded Newton-Raphson with Brent fallback.
    """
    schedule, _ = generate_schedule(bond, use_cache=True)
    accrued, ex_idx = compute_accrued_interest(bond, schedule)

    target_dirty = target_price + accrued if price_type == PriceType.CLEAN else target_price
    target_dirty_f = float(target_dirty)

    cfs: List[float] = []
    ts: List[float] = []
    for flow in schedule.flows:
        if flow.payment_date <= bond.settlement_date:
            continue
        is_ex = ex_idx is not None and flow.period_index == ex_idx
        cf = float(flow.principal_amount if is_ex else flow.total_cash_flow)
        t = float(
            year_fraction(
                start_date=bond.settlement_date,
                end_date=flow.payment_date,
                convention=bond.day_count_convention,
                ref_start=flow.ref_start,
                ref_end=flow.ref_end,
                frequency=bond.coupon_frequency,
                end_of_month=bond.end_of_month,
            )
        )
        cfs.append(cf)
        ts.append(t)

    m = float(bond.coupon_frequency.periods_per_year)
    comp = bond.compounding_convention

    # Determine valid domain lower bound
    if comp == CompoundingConvention.PERIODIC:
        domain_min = max(y_min, -m + 1e-4)
    elif comp == CompoundingConvention.ANNUAL:
        domain_min = max(y_min, -1.0 + 1e-4)
    else:
        domain_min = y_min

    non_monotonic_warning = any(cf < 0 for cf in cfs)

    if target_dirty_f <= 0:
        return YTMSolveResult(
            bond_id=bond.bond_id,
            ytm=None,
            status="INVALID_DOMAIN",
            dirty_price=target_dirty,
            clean_price=target_dirty - accrued,
            accrued_interest=accrued,
            price=target_price,
            diagnostics={
                "reason": "Target dirty price must be strictly positive.",
                "target_dirty_price": str(target_dirty),
            },
        )

    def objective(y_val: float) -> float:
        pv, _ = _eval_pv_and_deriv(cfs, ts, y_val, comp, m)
        return pv - target_dirty_f

    # Step 1: Bracket the root on [domain_min, y_max]
    grid = [domain_min, -0.25, -0.05, 0.0, 0.02, 0.05, 0.10, 0.25, 0.50, 1.0, y_max]
    grid = sorted({g for g in grid if domain_min <= g <= y_max})
    bracket: Optional[Tuple[float, float]] = None
    for i in range(len(grid) - 1):
        fa = objective(grid[i])
        fb = objective(grid[i + 1])
        if abs(fa) <= tol:
            bracket = (grid[i], grid[i])
            break
        if fa * fb <= 0:
            bracket = (grid[i], grid[i + 1])
            break

    if bracket is None:
        return YTMSolveResult(
            bond_id=bond.bond_id,
            ytm=None,
            status="BRACKET_FAILED",
            dirty_price=target_dirty,
            clean_price=target_dirty - accrued,
            accrued_interest=accrued,
            price=target_price,
            diagnostics={
                "reason": f"No sign change found in yield domain [{domain_min:.4f}, {y_max:.4f}].",
                "domain_min": domain_min,
                "domain_max": y_max,
                "non_monotonic_cash_flows": non_monotonic_warning,
            },
        )

    # Step 2: Safeguarded Newton-Raphson inside bracket [a, b]
    a, b = bracket
    if a == b:
        y_sol = a
        iters = 0
        method = "exact_grid_hit"
        converged = True
    else:
        fa = objective(a)
        fb = objective(b)
        y_cur = initial_guess if a < initial_guess < b else 0.5 * (a + b)
        method = "safeguarded_newton"
        converged = False
        iters = 0

        for it in range(1, max_iter + 1):
            iters = it
            pv, dpv = _eval_pv_and_deriv(cfs, ts, y_cur, comp, m)
            f_val = pv - target_dirty_f
            if abs(f_val) <= tol:
                converged = True
                break

            # Maintain bracket
            if f_val * fa < 0:
                b, fb = y_cur, f_val
            else:
                a, fa = y_cur, f_val

            if abs(dpv) < 1e-14:
                y_next = 0.5 * (a + b)
            else:
                y_next = y_cur - f_val / dpv
                if not (a < y_next < b):
                    y_next = 0.5 * (a + b)

            if abs(y_next - y_cur) <= tol and abs(f_val) <= 1e-8:
                y_cur = y_next
                converged = True
                break
            y_cur = y_next

        y_sol = y_cur
        if not converged:
            # Step 3: Brent fallback
            brent_y, b_iters, b_ok = _brent_root(objective, bracket[0], bracket[1], tol=tol, max_iter=max_iter)
            if b_ok and brent_y is not None:
                y_sol = brent_y
                iters += b_iters
                method = "brent_fallback"
                converged = True

    if not converged:
        return YTMSolveResult(
            bond_id=bond.bond_id,
            ytm=None,
            status="MAX_ITER_EXCEEDED",
            dirty_price=target_dirty,
            clean_price=target_dirty - accrued,
            accrued_interest=accrued,
            price=target_price,
            diagnostics={
                "iterations": iters,
                "bracket": [bracket[0], bracket[1]],
                "method": method,
                "non_monotonic_cash_flows": non_monotonic_warning,
            },
        )

    ytm_dec = Decimal(str(round(y_sol, 12)))
    verified = price_bond(bond, market_yield=ytm_dec, use_cache=True)
    residual = abs(verified.dirty_price - target_dirty)

    status = "NON_MONOTONIC_WARNING" if non_monotonic_warning else "CONVERGED"
    return YTMSolveResult(
        bond_id=bond.bond_id,
        ytm=ytm_dec,
        status=status,
        dirty_price=verified.dirty_price,
        clean_price=verified.clean_price,
        accrued_interest=verified.accrued_interest,
        price=verified.price,
        diagnostics={
            "iterations": iters,
            "method": method,
            "residual": str(residual),
            "bracket": [bracket[0], bracket[1]],
            "non_monotonic_cash_flows": non_monotonic_warning,
        },
    )
