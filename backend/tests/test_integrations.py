from datetime import timedelta

import httpx
from sqlalchemy import func, select

from app.db import utcnow
from app.models import IntegrationJob, Invoice, Order
from app.worker import claim_job, finish_job, process_one
from test_orders import place


def get_job(system):
    with system.factory() as session:
        return session.scalar(select(IntegrationJob))


def test_successful_invoice_sync(system):
    order = place(system).json()
    assert process_one(system.factory, system.settings, system.sender)["processed"]
    with system.factory() as session:
        saved = session.get(Order, order["id"])
        assert saved.status == "invoiced" and saved.invoice_id.startswith("INV-")
    assert get_job(system).status == "succeeded"
    assert not process_one(system.factory, system.settings, system.sender)["processed"]


def test_failure_before_invoice_then_retry(system):
    place(system)
    system.billing.put("/api/demo/control", json={"mode": "fail_next"}, headers=system.service_headers)
    process_one(system.factory, system.settings, system.sender)
    assert get_job(system).status == "retrying"
    with system.billing_factory() as session:
        assert session.scalar(select(func.count()).select_from(Invoice)) == 0
    process_one(system.factory, system.settings, system.sender)
    assert get_job(system).status == "succeeded"


def test_invoice_saved_but_acknowledgement_lost_has_exactly_one_invoice(system):
    order = place(system).json()
    system.billing.put("/api/demo/control", json={"mode": "lose_response_next"}, headers=system.service_headers)
    process_one(system.factory, system.settings, system.sender)
    assert get_job(system).status == "retrying"
    with system.billing_factory() as session:
        invoice_id = session.scalar(select(Invoice.id))
        assert session.scalar(select(func.count()).select_from(Invoice)) == 1
    process_one(system.factory, system.settings, system.sender)
    job = get_job(system)
    assert job.status == "succeeded" and job.invoice_id == invoice_id
    assert job.total_attempts == 2
    with system.billing_factory() as session:
        assert session.scalar(select(func.count()).select_from(Invoice)) == 1
    with system.factory() as session:
        assert session.get(Order, order["id"]).invoice_id == invoice_id


def test_limited_retries_then_manual_recovery_preserves_key(system):
    place(system)
    def fail(payload, key):
        return httpx.Response(503, json={"detail": "Unavailable"})
    for _ in range(3):
        process_one(system.factory, system.settings, fail)
    job = get_job(system)
    assert job.status == "failed" and job.attempts == 3
    assert not process_one(system.factory, system.settings, fail)["processed"]
    assert system.api.post("/api/integrations/" + job.id + "/retry",
                           headers=system.admin_headers).status_code == 200
    process_one(system.factory, system.settings, system.sender)
    recovered = get_job(system)
    assert recovered.id == job.id and recovered.status == "succeeded"
    assert recovered.attempts == 1 and recovered.total_attempts == 4


def test_permanent_billing_error_does_not_loop(system):
    place(system)
    process_one(system.factory, system.settings,
                lambda payload, key: httpx.Response(422, json={"detail": "Invalid invoice"}))
    assert get_job(system).status == "failed" and get_job(system).attempts == 1


def test_network_timeout_is_retryable(system):
    place(system)
    def timeout(payload, key):
        raise httpx.ReadTimeout("Timed out waiting for billing")
    process_one(system.factory, system.settings, timeout)
    assert get_job(system).status == "retrying"


def test_expired_lease_is_reclaimed_and_stale_worker_cannot_finish(system):
    place(system)
    first = claim_job(system.factory, system.settings)
    assert not claim_job(system.factory, system.settings)
    with system.factory() as session:
        job = session.get(IntegrationJob, first.id)
        job.locked_until = utcnow() - timedelta(seconds=1)
        session.commit()
    second = claim_job(system.factory, system.settings)
    assert second.id == first.id and second.token != first.token
    assert not finish_job(system.factory, system.settings, first, invoice_id="STALE-INVOICE")
    response = system.sender(second.payload, second.id)
    assert finish_job(system.factory, system.settings, second, invoice_id=response.json()["id"])
    assert get_job(system).status == "succeeded"


def test_final_expired_lease_is_exposed_for_manual_recovery(system):
    place(system)
    first = claim_job(system.factory, system.settings)
    with system.factory() as session:
        job = session.get(IntegrationJob, first.id)
        job.attempts = system.settings.max_attempts
        job.locked_until = utcnow() - timedelta(seconds=1)
        session.commit()
    assert claim_job(system.factory, system.settings) is None
    assert get_job(system).status == "failed"


def test_mismatched_billing_response_is_not_accepted(system):
    place(system)
    process_one(system.factory, system.settings,
                lambda payload, key: httpx.Response(200, json={
                    "id": "INV-WRONG", "order_id": "different-order",
                    "total_paise": payload["total_paise"], "currency": "INR",
                }))
    assert get_job(system).status == "retrying"
    with system.factory() as session:
        assert session.scalar(select(Order)).status == "confirmed"


def test_billing_authentication_and_payload_idempotency(system):
    place(system)
    job = get_job(system)
    assert system.billing.get("/api/invoices").status_code == 401
    first = system.sender(job.payload, job.id)
    replay = system.sender(job.payload, job.id)
    assert first.status_code == 201 and replay.status_code == 200
    changed = {**job.payload, "customer_name": "Different Company"}
    response = system.sender(changed, job.id)
    assert response.status_code == 409
    assert system.api.post("/api/integrations/" + job.id + "/retry",
                           headers=system.staff_headers).status_code == 403
