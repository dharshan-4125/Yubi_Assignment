# BondForge Empirical Benchmark Report

## 1. Environment & Methodology
- **Hardware**: Intel Core i5-8250U @ 1.60 GHz (4 cores / 8 logical processors)
- **OS**: Windows 10 (10.0.19045-SP0)
- **Python**: 3.13.5 (`numpy==2.2.1`, `pydantic==2.10.4`)
- **Dataset**: 50 distinct 10-year semiannual fixed-rate bond schedules (`30/360 US`, `FOLLOWING`, `US_SIFMA`) replicated across batch sizes `1`, `100`, `1,000`, and `10,000`.
- **Methodology**: Warmed schedule cache for steady-state batch runs; single-instrument benchmark ran 500 iterations after 1 warmup call.

---

## 2. Single-Instrument Pricing (500 Iterations)

| Mode | Throughput (bonds/s) | Avg (ms) | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---|---|---|---|---|
| Uncached Schedule (`Decimal`) | 820.11 | 1.2193 | 1.2134 | 1.3549 | 1.5104 |
| Cached Schedule (`Decimal`) | 1244.73 | 0.8034 | 0.7994 | 0.9216 | 1.2637 |

- **Cache Impact**: Immutable schedule caching (`SCHEDULE_CACHE`) improved single-instrument throughput by **+51.8%** and reduced P95 latency from `1.3549 ms` to `0.9216 ms`.
- **Memory**: RSS rose from `43.9 MB` to `44.2 MB` (`+0.3 MB`).

---

## 3. Batch Pricing (1 to 10,000 Bonds)

| Batch Size | Execution Mode | Elapsed (ms) | Throughput (bonds/s) | Process RSS (MB) |
|---|---|---|---|---|
| 1 | `sequential_decimal` | 0.23 | 4,334.6 | 43.4 |
| 1 | `vectorized_numpy` | 0.19 | 5,146.7 | 43.5 |
| 100 | `sequential_decimal` | 71.78 | 1,393.1 | 43.6 |
| 100 | `parallel_threadpool` | 81.89 | 1,221.1 | 44.3 |
| 100 | `vectorized_numpy` | 10.93 | 9,150.0 | 44.3 |
| 1,000 | `sequential_decimal` | 794.77 | 1,258.2 | 44.8 |
| 1,000 | `parallel_threadpool` | 760.06 | 1,315.7 | 47.6 |
| 1,000 | `vectorized_numpy` | 86.44 | 11,569.2 | 47.3 |
| 10,000 | `sequential_decimal` | 7,283.10 | 1,373.0 | 61.8 |
| 10,000 | `parallel_threadpool` | 7,273.73 | 1,374.8 | 66.4 |
| 10,000 | `vectorized_numpy` | 1,096.19 | 9,122.5 | 74.8 |

---

## 4. Bottleneck & 10x Scaling Analysis
- **GIL Bound on `Decimal` Threads**: `parallel_threadpool` (`1,374.8 b/s` at 10k) matches `sequential_decimal` (`1,373.0 b/s`) because Python's `decimal.Decimal` arithmetic holds the GIL.
- **Vectorized NumPy Advantage**: `vectorized_numpy` achieves **9,122.5–11,569.2 bonds/s** (6.6x–9.2x faster) while staying within `1e-8` of `Decimal` reference prices.
- **At 10x Workload (100,000 bonds/batch)**:
  - `Decimal` sequential would take ~73s; `vectorized_numpy` would take ~11s on a single process.
  - **Scaling Strategy**: Use `ProcessPoolExecutor` / multi-worker Uvicorn behind a load balancer for CPU-bound `Decimal` workloads, or chunked NumPy matrix evaluation (`chunk_size=10,000`) to bound peak RAM under 150 MB per worker.
