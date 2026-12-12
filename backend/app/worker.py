import logging
import time
import uuid
from dataclasses import dataclass
from datetime import timedelta

import httpx
from sqlalchemy import and_, or_, select, update

from .config import Settings
from .db import Base, make_engine, make_session_factory, utcnow
from .models import IntegrationJob, Order
from .services import record

logger = logging.getLogger("relay.worker")


@dataclass
class Claim:
    id: str
    order_id: str
    token: str
    attempts: int
    payload: dict


def claim_job(factory, settings):
    now = utcnow()
    eligible = or_(
        and_(IntegrationJob.status.in_(["pending", "retrying"]),
             IntegrationJob.next_attempt_at <= now),
        and_(IntegrationJob.status == "processing", IntegrationJob.locked_until <= now),
    )
    with factory() as session:
        # If a worker crashed on its last allowed attempt, expose it for manual recovery.
        session.execute(update(IntegrationJob).where(
            IntegrationJob.status == "processing", IntegrationJob.locked_until <= now,
            IntegrationJob.attempts >= settings.max_attempts,
        ).values(status="failed", lease_token=None, locked_until=None,
                 last_error="Worker lease expired on the final attempt; retry manually",
                 updated_at=now))
        session.commit()
        for _ in range(5):
            candidate = session.scalar(select(IntegrationJob.id).where(
                eligible, IntegrationJob.attempts < settings.max_attempts,
            ).order_by(IntegrationJob.next_attempt_at, IntegrationJob.created_at).limit(1))
            if not candidate:
                return None
            token = str(uuid.uuid4())
            # Compare-and-set works with PostgreSQL and SQLite; no in-memory queue or locks.
            changed = session.execute(update(IntegrationJob).where(
                IntegrationJob.id == candidate, eligible,
                IntegrationJob.attempts < settings.max_attempts,
            ).values(status="processing", lease_token=token,
                     locked_until=now + timedelta(seconds=settings.lease_seconds),
                     attempts=IntegrationJob.attempts + 1,
                     total_attempts=IntegrationJob.total_attempts + 1, updated_at=now))
            if changed.rowcount == 1:
                job = session.get(IntegrationJob, candidate)
                claim = Claim(job.id, job.order_id, token, job.attempts, dict(job.payload))
                session.commit()
                return claim
            session.rollback()
    return None


def finish_job(factory, settings, claim, invoice_id=None, error=None, retryable=True):
    now = utcnow()
    if error is None:
        values = dict(status="succeeded", invoice_id=invoice_id, last_error=None)
    else:
        failed = not retryable or claim.attempts >= settings.max_attempts
        delay = min(settings.retry_base_seconds * 2 ** (claim.attempts - 1), 300)
        values = dict(
            status="failed" if failed else "retrying", last_error=error[:1000],
            next_attempt_at=now + timedelta(seconds=delay),
        )
    with factory() as session:
        changed = session.execute(update(IntegrationJob).where(
            IntegrationJob.id == claim.id, IntegrationJob.status == "processing",
            IntegrationJob.lease_token == claim.token,
        ).values(**values, lease_token=None, locked_until=None, updated_at=now))
        if changed.rowcount != 1:
            session.rollback()
            return False  # A newer worker owns the lease; this result must be ignored.
        if error is None:
            session.execute(update(Order).where(
                Order.id == claim.order_id, Order.status == "confirmed",
            ).values(status="invoiced", invoice_id=invoice_id))
            record(session, "Billing worker", "invoice.synced", claim.order_id,
                   job_id=claim.id, invoice_id=invoice_id, attempt=claim.attempts)
        else:
            record(session, "Billing worker", "integration." + values["status"],
                   claim.order_id, job_id=claim.id, attempt=claim.attempts, error=error[:250])
        session.commit()
        return True


def process_one(factory, settings, sender=None):
    claim = claim_job(factory, settings)
    if not claim:
        return {"processed": False}
    try:
        if sender:
            response = sender(claim.payload, claim.id)
        else:
            with httpx.Client(timeout=5.0, trust_env=False) as client:
                response = client.post(settings.billing_url + "/api/invoices", json=claim.payload, headers={
                    "X-Service-Key": settings.billing_service_key, "Idempotency-Key": claim.id,
                })
        if response.status_code >= 400:
            retryable = response.status_code in (408, 429) or response.status_code >= 500
            message = f"Billing returned HTTP {response.status_code}"
            try:
                detail = response.json().get("detail")
                if isinstance(detail, str):
                    message += ": " + detail
            except (ValueError, AttributeError):
                pass
            finish_job(factory, settings, claim, error=message, retryable=retryable)
        else:
            data = response.json()
            invoice_id = data.get("id")
            if (not isinstance(invoice_id, str) or not invoice_id or
                    data.get("order_id") != claim.order_id or
                    data.get("total_paise") != claim.payload["total_paise"] or
                    data.get("currency") != claim.payload["currency"]):
                raise ValueError("Billing response did not match the order")
            finish_job(factory, settings, claim, invoice_id=invoice_id)
    except (httpx.HTTPError, ValueError, KeyError) as error:
        finish_job(factory, settings, claim, error=str(error) or type(error).__name__)
    logger.info("Processed billing job %s (attempt %s)", claim.id, claim.attempts)
    return {"processed": True, "job_id": claim.id}


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = Settings.from_env()
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    logger.info("Billing worker started")
    while True:
        try:
            if not process_one(factory, settings)["processed"]:
                time.sleep(1)
        except KeyboardInterrupt:
            break
        except Exception:
            logger.exception("Worker iteration failed; leased work will be recoverable")
            time.sleep(2)


if __name__ == "__main__":
    main()
