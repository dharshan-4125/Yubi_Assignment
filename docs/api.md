# BondForge REST API Reference

Base URL: `/api/v1`

## Health & Metrics
- `GET /health` — Service & database health check.
- `GET /api/v1/metrics` — Live pricing throughput, P50/P95/P99 latency, cache hit rate, and error counts.

## Bonds
- `POST /api/v1/bonds` — Create and validate a bond instrument.
- `GET /api/v1/bonds` — List bonds with pagination and filters (`issuer`, `currency`, `min_coupon`, `max_coupon`, `search`).
- `GET /api/v1/bonds/{bond_id}` — Retrieve full bond specification and conventions.

## Pricing & Analytics
- `POST /api/v1/pricing/price` — Price a bond (by `bond_id` or inline `bond` payload) at a given market yield.
- `POST /api/v1/pricing/yield` — Solve Yield-to-Maturity from a target clean or dirty price.
- `POST /api/v1/pricing/cashflows` — Generate and inspect the full cash-flow schedule and discount factors.
- `POST /api/v1/pricing/sensitivity` — Compute price-yield curve, parallel shifts, and optional demand elasticity.
- `POST /api/v1/pricing/duration` — Compute Macaulay duration, Modified duration, DV01, convexity, and current yield.
- `POST /api/v1/pricing/batch` — High-throughput batch pricing for up to 10,000 instruments with per-item error isolation.

## Market Data & Scenarios
- `POST /api/v1/market-data/import` — Import CSV or JSON market data snapshots with validation & stale/duplicate detection.
- `GET /api/v1/market-data` — Query latest market snapshots, yield curves, and provenance metadata.
- `POST /api/v1/scenarios` — Run multi-scenario yield/coupon/elasticity stress tests and persist results.
