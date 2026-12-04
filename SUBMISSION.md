# BondForge — Technical Submission

**Problem:** Problem 1 — High-Precision Bond Pricing Engine
**Candidate Name:** [Dharshan M]
**Institution & Roll Identifier:** [College of Engineering,Guindy| 2023103709]
**GitHub Repository Link:** [https://github.com/dharshan-4125/Yubi_Assignment]
**Target Commit Hash:** [Exact 7-to-40 character Git SHA]

## 1. Problem Definition
Institutional fixed-income desks require deterministic, high-throughput bond valuation that strictly honors market conventions (day-count fractions, business-day adjustments, stub periods, compounding rules) while supporting market data ingestion and demand-sensitivity analytics. Naive floating-point calculators introduce rounding drift, mis-handle irregular coupons, and fail silently on edge yields. BondForge solves Problem 1 with a 28-digit `Decimal` pricing engine, a safeguarded YTM solver, and a vectorized batch pipeline.

## 2. Solution Approach with Use Case
- **Step-by-step user flow**: (1) Register or select a bond (US Treasury `ACT_ACT_ICMA`, India G-Sec `THIRTY_360_US`, Eurobond `THIRTY_E_360`, or Zero-Coupon); (2) Term-sheet validation rejects invalid dates or unsupported option-embedded pricing; (3) `generate_schedule` produces an auditable, SHA-256-cached schedule; (4) `price_bond` computes `Decimal` Clean/Dirty prices and Accrued Interest, or `solve_ytm` solves YTM via safeguarded Newton + Brent; (5) Duration, DV01, convexity, and demand elasticity `Q(P) = Q0 * (P/P0)^(-epsilon)` evaluate yield shocks; (6) Batch endpoints price up to 10,000 instruments with error isolation.
- **Trade-off**: Contractual single-instrument pricing prioritizes exact 28-digit `Decimal` arithmetic over raw speed, while high-volume batch sweeps use a padded NumPy `float64` matrix evaluator cross-checked against `Decimal` outputs within `1e-8`.

## 3. User Interface Design
A React + TypeScript + Tailwind + Recharts terminal connects to FastAPI across eight views (light/dark theme): **Dashboard** (KPIs, latency, cache hit rate, batch trigger), **Bond Explorer** (search, filters, registration), **Pricing Workbench** (conventions, Clean/Dirty/Accrued, YTM solver), **Yield & Risk** (duration, DV01, convexity, price-yield & demand curves), **Cash-Flow Explorer** (schedule, discount factors, PVs), **Market Data** (yield curves, CSV import, stale flags), **Scenario Analysis** (shock matrix), and **Performance Monitor** (P50/P95/P99 latency, live batch runner).

## 4. System Architecture & Technical Approach
- **Formulation**: Dirty price is computed from first principles as `P_dirty = sum(CF_i / (1 + y/m)^(m * t_i))` (plus `ANNUAL` and `CONTINUOUS` compounding), with `P_clean = P_dirty - AI`. YTM solves `P_dirty(y) - P*_dirty = 0` using analytical derivatives inside a validated bracket `[domain_min, y_max]` with Brent fallback. Demand elasticity models `Q(P, y, s) = Q0 * (P/P0)^(-epsilon) * exp(beta*(y - y0) - gamma*s)` separately from valuation.
- **Stack**: Modular monolith using Python 3.13 / 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, PostgreSQL 16 (Alembic migrations + SQLite local fallback), NumPy, Pandas, `slowapi` rate limiting, `X-Request-ID` correlation, and Docker Compose (`postgres`, `backend`, `frontend` Nginx).

## 5. Invariants, Concurrency & Edge Conditions
Twelve core invariants are enforced and verified in `backend/tests/` via Pytest and Hypothesis:
- `Clean + Accrued == Dirty` and `Dirty == sum(PV_i)` hold to `1e-20` `Decimal` precision.
- Zero-coupon bonds emit zero periodic coupons and one redemption flow at maturity.
- Strict price monotonicity (`dP/dy < 0`) verified for positive-cash-flow fixed-rate bonds.
- Thread-safe `SCHEDULE_CACHE` (`threading.Lock`) guarantees cached vs. uncached and batch vs. single-bond parity.
- Edge cases tested: negative yields (`-1.5%`), leap-year Feb 29 EOM, short/long stub periods, YTM `BRACKET_FAILED` / `INVALID_DOMAIN` diagnostics, duplicate `bond_id` (`409`), CSV stale/duplicate detection, and batch error isolation.

## 6. Empirical Benchmarks & Performance Metrics
Executed via `benchmarks/benchmark_pricing.py` and `benchmarks/benchmark_batch.py` (Python 3.13.5, Intel Core i5-8250U 4C/8T, Windows 10):
- **Single-Instrument (500 iters)**: Uncached `820.11 bonds/s` (`avg 1.22 ms`, `P50 1.21 ms`, `P95 1.35 ms`, `P99 1.51 ms`); Cached `1,244.73 bonds/s` (`avg 0.80 ms`, `P50 0.80 ms`, `P95 0.92 ms`, `P99 1.26 ms`, **+51.8%** speedup).
- **Batch 100**: Sequential `71.78 ms` (`1,393.1 b/s`); Parallel ThreadPool `81.89 ms` (`1,221.1 b/s`); Vectorized NumPy `10.93 ms` (`9,150.0 b/s`).
- **Batch 1,000**: Sequential `794.77 ms` (`1,258.2 b/s`); Parallel ThreadPool `760.06 ms` (`1,315.7 b/s`); Vectorized NumPy `86.44 ms` (`11,569.2 b/s`).
- **Batch 10,000**: Sequential `7,283.10 ms` (`1,373.0 b/s`); Parallel ThreadPool `7,273.73 ms` (`1,374.8 b/s`); Vectorized NumPy `1,096.19 ms` (`9,122.5 b/s`, RSS `74.8 MB`).

## 7. Trade-Off Analysis & Scalability Limits
- **Modular Monolith vs. Microservices**: Chosen for transactional atomicity across bonds, pricing snapshots, and scenarios, and single-command `docker compose up --build` execution.
- **10x Bottleneck & Remediation**: Python's GIL limits `ThreadPoolExecutor` on pure-Python `Decimal` loops (`1,374.8 b/s` vs. `1,373.0 b/s` sequential). At 10x load (100,000 bonds), `vectorized_numpy` sustains ~9–11k bonds/s per process (~11s total); scaling `Decimal` workloads linearly requires `ProcessPoolExecutor` or multi-worker Uvicorn behind a load balancer with `chunk_size=10,000` to bound RSS below 150 MB/worker.

## 8. AI Assistance Audit Log
- **Tools used**: Antigravity AI coding assistant for architecture scaffolding, test generation, React UI views, and documentation.
- **Bug Diagnosed & Fixed**: During frontend build setup, `npm install` failed with `ERESOLVE` because `postcss@^10.4.24` conflicted with `autoprefixer`'s `postcss@^8.1.0` peer dependency, and `@types/react-dom@^18.3.15` was not found in the npm registry. Diagnosed from `npm` error logs and fixed in `frontend/package.json` (`postcss@^8.4.49`, `@types/react-dom@^18.3.0`), after which `tsc -b && vite build` passed cleanly.
