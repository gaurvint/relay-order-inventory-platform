import secrets
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from .config import Settings
from .db import BillingBase, make_engine, make_session_factory
from .models import BillingControl, Invoice
from .schemas import DemoControlInput, InvoiceInput
from .services import fingerprint


def create_billing_app(settings=None, engine=None):
    settings = settings or Settings.from_env()
    engine = engine or make_engine(settings.billing_database_url)
    factory = make_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_):
        BillingBase.metadata.create_all(engine)
        with factory() as session:
            if not session.get(BillingControl, 1):
                session.add(BillingControl(id=1))
                session.commit()
        yield

    app = FastAPI(title="Relay · Simulated Billing Service", lifespan=lifespan)
    app.state.session_factory = factory
    app.state.settings = settings

    def authorize(request: Request, x_service_key: str = Header(default="")):
        if not secrets.compare_digest(x_service_key, request.app.state.settings.billing_service_key):
            raise HTTPException(401, "Invalid billing service key")

    def serialize(invoice):
        return {
            "id": invoice.id, "order_id": invoice.order_id,
            "customer_name": invoice.customer_name, "total_paise": invoice.total_paise,
            "currency": invoice.currency, "created_at": invoice.created_at,
        }

    @app.get("/health")
    def health():
        with factory() as session:
            session.execute(select(1))
        return {"status": "ok", "service": "billing"}

    @app.get("/api/invoices", dependencies=[Depends(authorize)])
    def invoices():
        with factory() as session:
            return [serialize(x) for x in session.scalars(
                select(Invoice).order_by(Invoice.created_at.desc()).limit(500))]

    @app.post("/api/invoices", status_code=201, dependencies=[Depends(authorize)])
    def create_invoice(data: InvoiceInput, response: Response,
                       idempotency_key: str = Header(min_length=8, max_length=128)):
        payload = data.model_dump()
        request_hash = fingerprint(payload)
        with factory() as session:
            existing = session.scalar(select(Invoice).where(Invoice.idempotency_key == idempotency_key))
            if existing:
                if existing.request_hash != request_hash:
                    raise HTTPException(409, "Idempotency key reused with different invoice data")
                response.status_code = 200
                return serialize(existing)

            if settings.demo_mode:
                failed = session.execute(update(BillingControl).where(
                    BillingControl.id == 1, BillingControl.failures_remaining > 0
                ).values(failures_remaining=BillingControl.failures_remaining - 1))
                if failed.rowcount:
                    session.commit()
                    raise HTTPException(503, "Demo: billing unavailable before invoice creation")

            invoice = Invoice(
                id="INV-" + uuid.uuid4().hex[:12].upper(), order_id=data.order_id,
                idempotency_key=idempotency_key, request_hash=request_hash,
                customer_name=data.customer_name, total_paise=data.total_paise,
                currency=data.currency, items=[x.model_dump() for x in data.items],
            )
            try:
                session.add(invoice)
                session.flush()
                lose_response = False
                if settings.demo_mode:
                    changed = session.execute(update(BillingControl).where(
                        BillingControl.id == 1, BillingControl.lost_responses_remaining > 0
                    ).values(lost_responses_remaining=BillingControl.lost_responses_remaining - 1))
                    lose_response = changed.rowcount == 1
                session.commit()
            except IntegrityError:
                session.rollback()
                existing = session.scalar(select(Invoice).where(
                    Invoice.idempotency_key == idempotency_key))
                if existing and existing.request_hash == request_hash:
                    response.status_code = 200
                    return serialize(existing)
                raise HTTPException(409, "Invoice already exists or idempotency data conflicts") from None

            if lose_response:
                # Invoice is committed. A retry MUST return it instead of inserting another.
                raise HTTPException(503, "Demo: invoice saved, but acknowledgement was lost")
            return serialize(invoice)

    def demo_guard():
        if not settings.demo_mode:
            raise HTTPException(404, "Not found")

    @app.get("/api/demo/control", dependencies=[Depends(authorize), Depends(demo_guard)])
    def read_control():
        with factory() as session:
            control = session.get(BillingControl, 1)
            return {
                "failures_remaining": control.failures_remaining,
                "lost_responses_remaining": control.lost_responses_remaining,
            }

    @app.put("/api/demo/control", dependencies=[Depends(authorize), Depends(demo_guard)])
    def set_control(data: DemoControlInput):
        with factory() as session:
            session.execute(update(BillingControl).where(BillingControl.id == 1).values(
                failures_remaining=1 if data.mode == "fail_next" else 0,
                lost_responses_remaining=1 if data.mode == "lose_response_next" else 0,
            ))
            session.commit()
        return {"mode": data.mode}

    return app


app = create_billing_app()
