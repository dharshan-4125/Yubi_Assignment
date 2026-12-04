"""Pytest fixtures for BondForge unit and integration tests."""

from datetime import date
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.conventions.enums import (
    BusinessDayConvention,
    CompoundingConvention,
    CouponFrequency,
    DayCountConvention,
    HolidayCalendarType,
    PriceType,
    ScheduleDirection,
    StubType,
)
from app.main import app
from app.models.database import Base, get_db
from app.schemas.bond import BondBase
from app.services.seed_service import seed_initial_data


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    seed_initial_data(db)
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def standard_bond() -> BondBase:
    return BondBase(
        bond_id="TEST-UST-5Y",
        bond_name="Test Treasury 5.00% 2030",
        issuer="US Treasury",
        currency="USD",
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2025, 1, 15),
        settlement_date=date(2026, 7, 15),
        maturity_date=date(2030, 1, 15),
        redemption_value=Decimal("1000.00"),
        day_count_convention=DayCountConvention.THIRTY_360_US,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        holiday_calendar=HolidayCalendarType.NONE,
        compounding_convention=CompoundingConvention.PERIODIC,
        price_type=PriceType.CLEAN,
        schedule_direction=ScheduleDirection.BACKWARD,
        stub_type=StubType.SHORT_FIRST,
        end_of_month=False,
        market_yield=Decimal("0.05"),
    )
