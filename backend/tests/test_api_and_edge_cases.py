"""Integration tests for FastAPI endpoints and edge cases."""

from datetime import date
from decimal import Decimal
import pytest

from app.conventions.enums import CouponFrequency, ScheduleDirection, StubType
from app.pricing.schedule import generate_schedule
from app.schemas.bond import BondBase


def test_health_and_seeded_bonds(client):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"

    bonds = client.get("/api/v1/bonds")
    assert bonds.status_code == 200
    data = bonds.json()
    assert data["total"] >= 8


def test_create_bond_and_duplicate_rejection(client):
    payload = {
        "bond_id": "INT-TEST-01",
        "bond_name": "Integration Test Bond",
        "issuer": "Yubi Corp",
        "currency": "INR",
        "face_value": "1000.00",
        "coupon_rate": "0.0750",
        "coupon_frequency": "SEMIANNUAL",
        "issue_date": "2025-01-15",
        "settlement_date": "2026-12-07",
        "maturity_date": "2030-01-15",
        "market_yield": "0.0725",
    }
    r1 = client.post("/api/v1/bonds", json=payload)
    assert r1.status_code == 201
    assert "X-Request-ID" in r1.headers

    r2 = client.post("/api/v1/bonds", json=payload)
    assert r2.status_code == 409
    assert r2.json()["error_code"] == "DUPLICATE_INSTRUMENT"


def test_invalid_bond_configurations_rejected(client):
    # Maturity before issue
    bad_dates = {
        "bond_id": "BAD-DATE-01",
        "bond_name": "Bad Date Bond",
        "issuer": "Test",
        "currency": "USD",
        "face_value": "1000",
        "coupon_rate": "0.05",
        "issue_date": "2026-01-01",
        "settlement_date": "2026-02-01",
        "maturity_date": "2025-01-01",
    }
    assert client.post("/api/v1/bonds", json=bad_dates).status_code == 422

    # Option-embedded lattice pricing explicitly rejected
    bad_opt = {
        "bond_id": "BAD-OPT-01",
        "bond_name": "Callable Bond",
        "issuer": "Test",
        "currency": "USD",
        "face_value": "1000",
        "coupon_rate": "0.05",
        "issue_date": "2024-01-01",
        "settlement_date": "2026-02-01",
        "maturity_date": "2030-01-01",
        "call_date": "2028-01-01",
        "call_price": "1020",
        "option_pricing_enabled": True,
    }
    assert client.post("/api/v1/bonds", json=bad_opt).status_code == 422


def test_pricing_yield_cashflows_duration_sensitivity_scenarios(client):
    p = client.post("/api/v1/pricing/price", json={"bond_id": "UST-10Y-2034"})
    assert p.status_code == 200
    p_data = p.json()
    assert Decimal(p_data["clean_price"]) > 0

    y = client.post(
        "/api/v1/pricing/yield",
        json={
            "bond_id": "UST-10Y-2034",
            "target_price": p_data["clean_price"],
            "price_type": "CLEAN",
        },
    )
    assert y.status_code == 200
    assert y.json()["status"] == "CONVERGED"

    cf = client.post("/api/v1/pricing/cashflows", json={"bond_id": "UST-10Y-2034"})
    assert cf.status_code == 200
    assert len(cf.json()["cash_flows"]) > 0

    dur = client.post("/api/v1/pricing/duration", json={"bond_id": "UST-10Y-2034"})
    assert dur.status_code == 200
    assert Decimal(dur.json()["modified_duration"]) > 0
    assert Decimal(dur.json()["dv01"]) > 0

    sens = client.post(
        "/api/v1/pricing/sensitivity",
        json={
            "bond_id": "UST-10Y-2034",
            "elasticity_params": {"baseline_demand": 1000, "elasticity": 1.25},
        },
    )
    assert sens.status_code == 200
    assert len(sens.json()["points"]) == 9

    scen = client.post(
        "/api/v1/scenarios",
        json={"bond_id": "UST-10Y-2034", "yield_shifts_bps": [-50, 0, 50]},
    )
    assert scen.status_code == 200
    assert len(scen.json()["scenarios"]) == 3


def test_batch_with_invalid_instrument_isolates_error(client):
    res = client.post(
        "/api/v1/pricing/batch",
        json={
            "items": [
                {"bond_id": "UST-10Y-2034"},
                {"bond_id": "NON-EXISTENT-999"},
                {"bond_id": "ZERO-UST-2029"},
            ],
            "parallel": True,
            "use_vectorized": False,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total_items"] == 3
    assert body["succeeded"] == 2
    assert body["failed"] == 1
    assert body["results"][1]["status"] == "ERROR"


def test_market_data_import_and_stale_detection(client):
    csv_content = (
        "instrument_id,curve_name,tenor_years,currency,yield_value,timestamp,source\n"
        "TEST_2Y,USD_TREASURY,2.0,USD,0.0420,2020-01-01T00:00:00Z,TEST_FEED\n"
        "TEST_2Y,USD_TREASURY,2.0,USD,0.0420,2020-01-01T00:00:00Z,TEST_FEED\n"
    )
    res = client.post(
        "/api/v1/market-data/import-csv",
        files={"file": ("test.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200
    assert res.json()["inserted"] == 1
    assert res.json()["stale_detected"] == 1

    md = client.get("/api/v1/market-data?curve_name=USD_TREASURY")
    assert md.status_code == 200
    assert any(item["instrument_id"] == "TEST_2Y" and item["is_stale"] for item in md.json()["items"])


def test_short_and_long_stub_schedules():
    # Issue 2025-09-01, Maturity 2027-05-15 -> irregular first period
    short_bond = BondBase(
        bond_id="STUB-SHORT",
        bond_name="Short Stub",
        issuer="Test",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2025, 9, 1),
        settlement_date=date(2026, 1, 15),
        maturity_date=date(2027, 5, 15),
        schedule_direction=ScheduleDirection.BACKWARD,
        stub_type=StubType.SHORT_FIRST,
    )
    sched_short, _ = generate_schedule(short_bond, use_cache=False)
    assert sched_short.flows[0].is_stub is True
    assert len(sched_short.flows) == 4  # Sep25-Nov25 (stub), Nov25-May26, May26-Nov26, Nov26-May27

    long_bond = short_bond.model_copy(update={"stub_type": StubType.LONG_FIRST})
    sched_long, _ = generate_schedule(long_bond, use_cache=False)
    assert sched_long.flows[0].is_stub is True
    assert len(sched_long.flows) == 3  # Sep25-May26 (merged long stub), May26-Nov26, Nov26-May27
