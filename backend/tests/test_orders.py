from concurrent.futures import ThreadPoolExecutor

from fastapi import HTTPException
from sqlalchemy import func, select

from app.models import AuditLog, IntegrationJob, Order, Product, User
from app.schemas import OrderInput
from app.services import create_order
from app.worker import process_one


def payload(system, quantity=2):
    return {"customer_id": system.customer_id,
            "items": [{"product_id": system.product_id, "quantity": quantity}], "notes": ""}


def place(system, key="order-key-0001", quantity=2):
    return system.api.post("/api/orders", json=payload(system, quantity),
                           headers={**system.admin_headers, "Idempotency-Key": key})


def test_authentication_and_staff_permissions(system):
    assert system.api.get("/api/products").status_code == 401
    assert system.api.get("/api/products", headers={"Authorization": "Bearer broken"}).status_code == 401
    assert system.api.get("/api/products", headers=system.staff_headers).status_code == 200
    assert system.api.post("/api/products/" + system.product_id + "/stock",
                           json={"delta": 3, "reason": "Delivery"},
                           headers=system.staff_headers).status_code == 403
    assert system.api.post("/api/demo/process-next", headers=system.staff_headers).status_code == 403


def test_wrong_password_and_missing_idempotency_key(system):
    assert system.api.post("/api/auth/login", json={
        "email": "admin@relay.example", "password": "wrong",
    }).status_code == 401
    assert system.api.post("/api/orders", json=payload(system),
                           headers=system.admin_headers).status_code == 422


def test_order_reserves_stock_and_outbox_in_same_commit(system):
    response = place(system)
    assert response.status_code == 201, response.text
    order = response.json()
    assert order["total_paise"] == 999800
    assert order["status"] == "confirmed"
    with system.factory() as session:
        product = session.get(Product, system.product_id)
        assert (product.stock_on_hand, product.stock_reserved) == (10, 2)
        job = session.scalar(select(IntegrationJob))
        assert job.order_id == order["id"] and job.status == "pending"
        assert job.payload["total_paise"] == order["total_paise"]
        assert session.scalar(select(func.count()).select_from(AuditLog)) == 1


def test_insufficient_second_item_rolls_back_all_reservations(system):
    data = payload(system)
    # Determine iteration order so a successful reservation precedes the failure.
    with system.factory() as session:
        low = session.get(Product, max(system.product_id, system.second_id))
        low.stock_on_hand = 1
        first = session.get(Product, min(system.product_id, system.second_id))
        first.stock_on_hand = 10
        session.commit()
    data["items"] = [{"product_id": system.product_id, "quantity": 3},
                     {"product_id": system.second_id, "quantity": 3}]
    response = system.api.post("/api/orders", json=data, headers={
        **system.admin_headers, "Idempotency-Key": "rollback-key-0001",
    })
    assert response.status_code == 409
    with system.factory() as session:
        assert all(p.stock_reserved == 0 for p in session.scalars(select(Product)))
        assert session.scalar(select(func.count()).select_from(Order)) == 0
        assert session.scalar(select(func.count()).select_from(IntegrationJob)) == 0


def test_duplicate_order_is_replayed_without_reserving_twice(system):
    first, second = place(system), place(system)
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json()["id"] == second.json()["id"]
    with system.factory() as session:
        assert session.get(Product, system.product_id).stock_reserved == 2
        assert session.scalar(select(func.count()).select_from(IntegrationJob)) == 1


def test_idempotency_key_rejects_changed_payload(system):
    assert place(system).status_code == 201
    assert place(system, quantity=3).status_code == 409


def test_validation_rejects_negative_quantity_and_duplicate_product(system):
    data = payload(system, -1)
    assert system.api.post("/api/orders", json=data, headers={
        **system.admin_headers, "Idempotency-Key": "negative-key-001",
    }).status_code == 422
    data = payload(system)
    data["items"] *= 2
    assert system.api.post("/api/orders", json=data, headers={
        **system.admin_headers, "Idempotency-Key": "duplicate-key-001",
    }).status_code == 422


def test_concurrent_orders_cannot_oversell(system):
    def attempt(index):
        with system.factory() as session:
            user = session.get(User, system.admin_id)
            try:
                create_order(session, user, OrderInput(**payload(system, 7)), f"concurrency-key-{index}")
                return 201
            except HTTPException as error:
                return error.status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(attempt, [1, 2]))
    assert sorted(outcomes) == [201, 409]
    with system.factory() as session:
        assert session.get(Product, system.product_id).stock_reserved == 7
        assert session.scalar(select(func.count()).select_from(Order)) == 1


def test_cannot_remove_reserved_stock(system):
    place(system, quantity=8)
    response = system.api.post("/api/products/" + system.product_id + "/stock",
                               json={"delta": -3, "reason": "Damaged units"},
                               headers=system.admin_headers)
    assert response.status_code == 409


def test_fulfilment_requires_invoice_and_is_idempotent(system):
    order = place(system).json()
    endpoint = "/api/orders/" + order["id"] + "/fulfil"
    assert system.api.post(endpoint, headers=system.admin_headers).status_code == 409
    assert process_one(system.factory, system.settings, system.sender)["processed"]
    response = system.api.post(endpoint, headers=system.admin_headers)
    assert response.status_code == 200 and response.json()["status"] == "fulfilled"
    assert system.api.post(endpoint, headers=system.admin_headers).status_code == 200
    with system.factory() as session:
        p = session.get(Product, system.product_id)
        assert (p.stock_on_hand, p.stock_reserved) == (8, 0)


def test_inventory_adjustment_and_customer_creation_are_audited(system):
    assert system.api.post("/api/products/" + system.product_id + "/stock",
                           json={"delta": 5, "reason": "Supplier shipment"},
                           headers=system.admin_headers).status_code == 200
    assert system.api.post("/api/customers", json={
        "name": "New Contact", "email": "new@company.example", "company": "New Company",
    }, headers=system.staff_headers).status_code == 201
    logs = system.api.get("/api/audit", headers=system.admin_headers).json()
    assert {x["action"] for x in logs} >= {"inventory.adjusted", "customer.created"}


def test_dashboard_uses_real_persisted_totals(system):
    place(system)
    process_one(system.factory, system.settings, system.sender)
    result = system.api.get("/api/dashboard", headers=system.admin_headers)
    assert result.status_code == 200, result.text
    data = result.json()
    assert data["order_count"] == 1
    assert data["invoiced_total_paise"] == 999800
    assert data["reserved_units"] == 2
    assert data["integration_counts"] == {"succeeded": 1}
