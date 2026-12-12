from dataclasses import replace
import os
from types import SimpleNamespace
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.billing import create_billing_app
from app.config import Settings
from app.db import make_engine
from app.main import create_app
from app.models import Customer, Product, User
from app.security import passwords


@pytest.fixture(scope="session")
def password_hash():
    return passwords.hash("TestPassword123!")


def pytest_addoption(parser):
    parser.addoption("--postgres-url", default=os.getenv("RELAY_TEST_DATABASE_URL"),
                     help="Run the suite in fresh isolated schemas on this PostgreSQL database")


@pytest.fixture
def system(tmp_path, password_hash, request):
    settings = replace(
        Settings(), database_url="sqlite:///" + str(tmp_path / "orders.db"),
        billing_database_url="sqlite:///" + str(tmp_path / "billing.db"),
        retry_base_seconds=0, max_attempts=3,
    )
    postgres_url = request.config.getoption("--postgres-url")
    root_engine = None
    if postgres_url:
        root_engine = make_engine(postgres_url)
        prefix = "relay_test_" + uuid.uuid4().hex
        order_schema, billing_schema = prefix + "_orders", prefix + "_billing"
        with root_engine.begin() as connection:
            connection.execute(text('CREATE SCHEMA "' + order_schema + '"'))
            connection.execute(text('CREATE SCHEMA "' + billing_schema + '"'))
        engine = make_engine(postgres_url).execution_options(
            schema_translate_map={None: order_schema})
        billing_engine = make_engine(postgres_url).execution_options(
            schema_translate_map={None: billing_schema})
    else:
        engine = make_engine(settings.database_url)
        billing_engine = make_engine(settings.billing_database_url)
    app = create_app(settings, engine)
    billing_app = create_billing_app(settings, billing_engine)
    with TestClient(app) as client, TestClient(billing_app) as billing:
        factory = app.state.session_factory
        with factory() as session:
            admin = User(email="admin@relay.example", name="Admin", role="admin", password_hash=password_hash)
            staff = User(email="staff@relay.example", name="Staff", role="staff", password_hash=password_hash)
            customer = Customer(name="Mira Shah", email="mira@company.example", company="Example Company")
            product = Product(sku="TEST-01", name="Keyboard", category="Peripherals",
                              unit_price_paise=499900, stock_on_hand=10, reorder_point=2)
            second = Product(sku="TEST-02", name="Mouse", category="Peripherals",
                             unit_price_paise=129900, stock_on_hand=1, reorder_point=2)
            session.add_all([admin, staff, customer, product, second])
            session.commit()
            ids = dict(admin_id=admin.id, product_id=product.id, second_id=second.id, customer_id=customer.id)
        def login(email):
            response = client.post("/api/auth/login", json={"email": email, "password": "TestPassword123!"})
            assert response.status_code == 200, response.text
            return {"Authorization": "Bearer " + response.json()["access_token"]}
        admin_headers = login("admin@relay.example")
        staff_headers = login("staff@relay.example")
        service_headers = {"X-Service-Key": settings.billing_service_key}
        def sender(payload, key):
            return billing.post("/api/invoices", json=payload, headers={
                **service_headers, "Idempotency-Key": key,
            })
        app.state.billing_sender = sender
        yield SimpleNamespace(
            api=client, billing=billing, factory=factory,
            billing_factory=billing_app.state.session_factory,
            settings=settings, admin_headers=admin_headers, staff_headers=staff_headers,
            service_headers=service_headers, sender=sender, **ids,
        )
    engine.dispose()
    billing_engine.dispose()
    if root_engine:
        with root_engine.begin() as connection:
            # Only schemas created by this fixture, with generated identifiers, are removed.
            connection.execute(text('DROP SCHEMA "' + order_schema + '" CASCADE'))
            connection.execute(text('DROP SCHEMA "' + billing_schema + '" CASCADE'))
        root_engine.dispose()
