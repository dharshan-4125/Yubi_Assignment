# BondForge System Architecture

## Overview
BondForge is a modular fixed-income pricing and analytics platform built with a clean layered architecture:

1. **Core & Config (`app/core/`)**: Environment-driven Pydantic settings, structured JSON logging with request IDs, rate limiting, and custom domain exceptions.
2. **Conventions Engine (`app/conventions/`)**: Strategy classes for day-count fractions (`ACT_ACT_ISDA`, `ACT_ACT_ICMA`, `ACT_360`, `ACT_365_FIXED`, `THIRTY_360_US`, `THIRTY_E_360`), business-day adjustments, holiday calendars, and compounding rules.
3. **Schedule Generator (`app/pricing/schedule.py`)**: Pure, deterministic schedule generation decoupled from pricing, with thread-safe LRU caching keyed by immutable schedule specification hash.
4. **Pricing & Solver (`app/pricing/engine.py`, `app/pricing/ytm_solver.py`, `app/pricing/batch.py`)**:
   - Exact `Decimal` DCF pricer for single-instrument contractual accuracy.
   - Vectorized NumPy batch pricer + `ThreadPoolExecutor` / `ProcessPoolExecutor` support for high-throughput workloads.
   - Safeguarded Newton-Raphson + Brent's method YTM solver with explicit convergence diagnostics.
5. **Analytics & Elasticity (`app/analytics/`)**: Macaulay/Modified duration, DV01, convexity, parallel yield shift scenarios, and the configurable Price Elasticity of Demand model.
6. **Market Data Engine (`app/market_data/`)**: Provider abstraction with offline sample dataset, CSV/JSON ingestion, schema normalization, stale-data detection, and duplicate rejection.
7. **Persistence (`app/models/`, `app/repositories/`)**: SQLAlchemy 2.0 ORM with PostgreSQL (and SQLite fallback for local unit tests), separating mutable bond definitions from immutable pricing snapshots.
8. **API & UI (`app/api/`, `frontend/`)**: FastAPI REST endpoints + React/TypeScript/Tailwind/Recharts institutional analytics terminal.
