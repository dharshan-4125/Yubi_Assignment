# BondForge Correctness Invariants

BondForge enforces 12 core mathematical and architectural invariants, verified by `backend/tests/test_invariants.py` (including Hypothesis property-based tests):

1. **Unique Cash-Flow Generation**: Every valid scheduled coupon and principal cash flow is generated exactly once, with strictly increasing payment dates.
2. **Maturity Redemption**: The final redemption payment occurs at the adjusted (or unadjusted per convention) maturity date.
3. **Schedule Rule Conformance**: Coupon dates strictly follow `schedule_direction`, `business_day_convention`, `holiday_calendar`, `end_of_month`, and `stub_type`.
4. **DCF Summation Identity**: Dirty price equals $\sum_i CF_i \cdot DF_i$ across all cash flows after settlement.
5. **Clean-Dirty-Accrued Identity**: $P_{\text{clean}} + AI = P_{\text{dirty}}$ holds to full `Decimal` precision under the configured convention.
6. **Zero-Coupon Cash-Flow Invariant**: Zero-coupon bonds (`coupon_rate == 0` or `frequency == ZERO`) generate zero periodic coupon payments and exactly one redemption cash flow at maturity.
7. **Discount Factor Validity**: Under valid yield domain ($1 + y/m > 0$ for periodic; $1 + y > 0$ for annual; any real $y$ for continuous), every discount factor $DF_i > 0$ and is finite.
8. **Date Configuration Rejection**: Invalid date orders (`maturity_date <= issue_date`, `settlement_date < issue_date`, `settlement_date >= maturity_date`) are rejected with explicit validation errors.
9. **Batch vs. Single-Bond Parity**: Batch pricing returns the exact same price, accrued interest, clean price, and dirty price as independent single-bond pricing (within `1e-8` for vectorized float64 path, exact for Decimal path).
10. **Cached vs. Uncached Parity**: Cached schedule calculations produce identical cash flows and prices to uncached calculations; cache keys include a deterministic hash of all schedule-affecting conventions.
11. **Explicit Solver Convergence Reporting**: YTM solver never silently returns unconverged guesses; it always emits `status`, `iterations`, `residual`, and `bracket`.
12. **Determinism**: Identical inputs, market data, and convention versions always produce bit-for-bit identical results.

## Monotonicity Scope
For conventional fixed-rate bullet bonds with strictly positive cash flows ($CF_i > 0$ for all $i$) and $t_i > 0$:
$$\frac{\partial P_{\text{dirty}}}{\partial y} < 0$$
This monotonicity property is tested via Hypothesis for all standard fixed-rate bullet bonds. It is **not** assumed for pathological/negative-cash-flow instruments.
