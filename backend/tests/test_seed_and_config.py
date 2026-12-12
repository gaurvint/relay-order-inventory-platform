from dataclasses import replace

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select

from app.billing import create_billing_app
from app.config import Settings
from app.db import Base, make_engine, make_session_factory
from app.main import create_app
from app.models import Customer, IntegrationJob, Order, Product, User
from app.seed import seed_demo


def test_seed_is_repeatable_after_new_customers_are_added(tmp_path):
    engine = make_engine("sqlite:///" + str(tmp_path / "seed.db"))
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    seed_demo(factory)
    with factory() as session:
        session.add(Customer(name="A New Contact", email="new@added.example", company="AAA First"))
        session.commit()
    seed_demo(factory)
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Order)) == 3
        assert session.scalar(select(func.count()).select_from(IntegrationJob)) == 3
        assert session.scalar(select(func.count()).select_from(Product)) == 6
        assert session.scalar(select(func.count()).select_from(User)) == 2
    engine.dispose()


def test_non_demo_requires_strong_secrets(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        Settings.from_env()


def test_demo_control_is_unavailable_outside_demo_mode(tmp_path):
    settings = replace(Settings(), demo_mode=False)
    engine = make_engine("sqlite:///" + str(tmp_path / "normal.db"))
    billing_engine = make_engine("sqlite:///" + str(tmp_path / "billing.db"))
    with TestClient(create_app(settings, engine)) as client:
        assert client.put("/api/demo/billing", json={"mode": "normal"}).status_code == 404
    with TestClient(create_billing_app(settings, billing_engine)) as client:
        assert client.put("/api/demo/control", json={"mode": "normal"}, headers={
            "X-Service-Key": settings.billing_service_key,
        }).status_code == 404
    engine.dispose()
    billing_engine.dispose()
