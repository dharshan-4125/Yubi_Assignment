# BondForge — High-Precision Bond Pricing & Analytics Engine

**Problem Statement 1 (Yubi Engineering Campus Challenge)**  
A deterministic, institutional fixed-income pricing engine with modular term-sheet conventions, exact `Decimal` DCF valuation, safeguarded YTM root-finding, market data ingestion, analytical price elasticity of demand, high-throughput batch processing, and a React/TypeScript analytics terminal.

---

## Architecture Overview
- **Backend (`backend/app/`)**: Python 3.12+/3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, PostgreSQL (with SQLite local fallback), NumPy, Pandas, SlowAPI rate limiting, and structured JSON logging with `X-Request-ID`.
- **Financial Core**:
  - `conventions/`: Strategy classes for `ACT_ACT_ISDA`, `ACT_ACT_ICMA`, `ACT_360`, `ACT_365_FIXED`, `THIRTY_360_US`, `THIRTY_E_360`, business-day adjusters, and `US_SIFMA`, `TARGET2`, `IN_MUMBAI` calendars.
  - `pricing/schedule.py`: Decoupled backward/forward coupon schedule generator with stub & EOM rules and thread-safe LRU caching (`SCHEDULE_CACHE`).
  - `pricing/engine.py`: Exact 28-digit `Decimal` DCF pricer (`Clean + Accrued = Dirty`).
  - `pricing/ytm_solver.py`: Safeguarded Newton-Raphson with Brent fallback and explicit solver status diagnostics.
  - `analytics/`: Macaulay/Modified duration, DV01, convexity, parallel shifts, and configurable `BondDemandModel` for price elasticity of demand.
- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React (8 institutional views, dark/light theme).

Detailed documentation:
- [Architecture](docs/architecture.md)
- [Financial Formulas](docs/financial_formulas.md)
- [Supported Conventions](docs/conventions.md)
- [Correctness Invariants](docs/invariants.md)
- [API Reference](docs/api.md)

---

## One-Command Execution (Docker Compose)

```bash
cd bondforge
docker compose up --build
```

- **Frontend UI**: http://localhost:3000
- **Backend API & Swagger Docs**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

On startup, the backend initializes the database schema and idempotently seeds `datasets/sample_bonds.csv` (8 instruments) and `datasets/sample_market_data.csv` (offline sample yield curves & quotes).

---

## Local Development Setup

### Backend
```bash
cd bondforge/backend
python -m venv .venv
# Windows: .\.venv\Scripts\activate | Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd bondforge/frontend
npm install
npm run dev
```

---

## Testing & Verification

```bash
cd bondforge/backend
pytest -v
```
Runs 26 automated tests covering:
- All 6 day-count conventions (leap years, Feb EOM, year-boundary splits)
- Independent `float64` reference oracle tests (par, between-coupons, zero-coupon, negative yield)
- Safeguarded Newton + Brent YTM round-trip & failure modes
- Hypothesis property-based invariant tests (`Clean + Accrued == Dirty`, DCF summation, monotonicity, batch & cache parity)
- FastAPI integration tests & edge cases

---

## Benchmarking

```bash
cd bondforge
python benchmarks/benchmark_pricing.py
python benchmarks/benchmark_batch.py
```
See [benchmarks/benchmark_report.md](benchmarks/benchmark_report.md) for measured throughput, P50/P95/P99 latency, and 10x scaling analysis.

---

## Sample API Requests

### Price a Bond
```bash
curl -X POST http://localhost:8000/api/v1/pricing/price \
  -H "Content-Type: application/json" \
  -d '{"bond_id": "UST-10Y-2034", "market_yield": 0.0442}'
```

### Solve Yield-to-Maturity
```bash
curl -X POST http://localhost:8000/api/v1/pricing/yield \
  -H "Content-Type: application/json" \
  -d '{"bond_id": "UST-10Y-2034", "target_price": 98.75, "price_type": "CLEAN"}'
```

---

## Limitations
- Option-embedded (callable/putable) lattice pricing is intentionally unsupported and rejected with `422 Unprocessable Entity`.
- Floating-rate and inflation-linked bonds are outside the current fixed-rate DCF scope.
- `IN_MUMBAI` calendar includes fixed national/bank holidays; lunar-based holidays require external calendar overrides.
- Market data operates in `offline_sample` mode unless external feeds are imported via `/api/v1/market-data/import`.
