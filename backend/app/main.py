from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from .config import Settings
from .db import Base, make_engine, make_session_factory
from .models import AuditLog, Customer, IntegrationJob, Order, Product, User
from .schemas import CustomerInput, DemoControlInput, Login, OrderInput, ProductInput, StockAdjustment
from .security import DUMMY_HASH, admin_user, current_user, get_db, issue_token, passwords
from .services import create_order, customer_json, fulfil_order, order_json, product_json, record, retry_job
from .worker import process_one


def create_app(settings=None, engine=None):
    settings = settings or Settings.from_env()
    engine = engine or make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_):
        Base.metadata.create_all(engine)
        yield

    app = FastAPI(title="Relay · Order & Inventory API", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.session_factory = make_session_factory(engine)
    app.state.billing_sender = None
    app.add_middleware(
        CORSMiddleware, allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST", "PUT"], allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    )

    @app.get("/health")
    def health(session=Depends(get_db)):
        session.execute(select(1))
        return {"status": "ok", "service": "orders"}

    @app.get("/api/config")
    def config():
        return {"demo_mode": settings.demo_mode, "currency": "INR"}

    @app.post("/api/auth/login")
    def login(data: Login, session=Depends(get_db)):
        user = session.scalar(select(User).where(User.email == str(data.email).lower()))
        if not passwords.verify(data.password, user.password_hash if user else DUMMY_HASH) or not user:
            raise HTTPException(401, "Incorrect email or password")
        return {
            "access_token": issue_token(user, settings), "token_type": "bearer",
            "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role},
        }

    @app.get("/api/auth/me")
    def me(user=Depends(current_user)):
        return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}

    @app.get("/api/products")
    def products(session=Depends(get_db), user=Depends(current_user)):
        return [product_json(x) for x in session.scalars(select(Product).order_by(Product.name))]

    @app.post("/api/products", status_code=201)
    def add_product(data: ProductInput, session=Depends(get_db), user=Depends(admin_user)):
        product = Product(**data.model_dump())
        product.sku = product.sku.upper()
        session.add(product)
        try:
            session.flush()
            record(session, user.name, "product.created", product.id, sku=product.sku)
            session.commit()
        except IntegrityError:
            session.rollback()
            raise HTTPException(409, "A product with this SKU already exists") from None
        return product_json(product)

    @app.post("/api/products/{product_id}/stock")
    def adjust_stock(product_id: str, data: StockAdjustment,
                     session=Depends(get_db), user=Depends(admin_user)):
        changed = session.execute(update(Product).where(
            Product.id == product_id,
            Product.stock_on_hand + data.delta >= Product.stock_reserved,
            Product.stock_on_hand + data.delta <= 2_000_000,
        ).values(stock_on_hand=Product.stock_on_hand + data.delta))
        if changed.rowcount != 1:
            session.rollback()
            raise HTTPException(409, "Adjustment exceeds stock limits or would remove reserved stock")
        record(session, user.name, "inventory.adjusted", product_id, delta=data.delta, reason=data.reason)
        session.commit()
        return product_json(session.get(Product, product_id))

    @app.get("/api/customers")
    def customers(session=Depends(get_db), user=Depends(current_user)):
        return [customer_json(x) for x in session.scalars(select(Customer).order_by(Customer.company))]

    @app.post("/api/customers", status_code=201)
    def add_customer(data: CustomerInput, session=Depends(get_db), user=Depends(current_user)):
        customer = Customer(**data.model_dump())
        customer.email = customer.email.lower()
        session.add(customer)
        try:
            session.flush()
            record(session, user.name, "customer.created", customer.id, company=customer.company)
            session.commit()
        except IntegrityError:
            session.rollback()
            raise HTTPException(409, "A customer with this email already exists") from None
        return customer_json(customer)

    @app.get("/api/orders")
    def orders(session=Depends(get_db), user=Depends(current_user)):
        return [order_json(x) for x in session.scalars(
            select(Order).order_by(Order.created_at.desc()).limit(200))]

    @app.post("/api/orders", status_code=201)
    def add_order(data: OrderInput, response: Response,
                  idempotency_key: str = Header(min_length=8, max_length=128),
                  session=Depends(get_db), user=Depends(current_user)):
        order, replay = create_order(session, user, data, idempotency_key)
        if replay:
            response.status_code = 200
        return order_json(order)

    @app.post("/api/orders/{order_id}/fulfil")
    def fulfil(order_id: str, session=Depends(get_db), user=Depends(current_user)):
        return order_json(fulfil_order(session, user, order_id))

    @app.get("/api/integrations")
    def integrations(session=Depends(get_db), user=Depends(current_user)):
        rows = session.execute(select(IntegrationJob, Order.number, Customer.company)
            .join(Order, IntegrationJob.order_id == Order.id)
            .join(Customer, Order.customer_id == Customer.id)
            .order_by(IntegrationJob.created_at.desc()).limit(200))
        return [{
            "id": j.id, "order_id": j.order_id, "order_number": number, "customer": company,
            "status": j.status, "attempts": j.attempts, "total_attempts": j.total_attempts,
            "next_attempt_at": j.next_attempt_at, "last_error": j.last_error,
            "invoice_id": j.invoice_id, "created_at": j.created_at, "updated_at": j.updated_at,
        } for j, number, company in rows]

    @app.post("/api/integrations/{job_id}/retry")
    def retry(job_id: str, session=Depends(get_db), user=Depends(admin_user)):
        retry_job(session, user, job_id)
        return {"status": "pending"}

    @app.get("/api/audit")
    def audit(session=Depends(get_db), user=Depends(current_user)):
        return [{
            "id": x.id, "actor": x.actor, "action": x.action,
            "entity_id": x.entity_id, "details": x.details, "created_at": x.created_at,
        } for x in session.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100))]

    @app.get("/api/dashboard")
    def dashboard(session=Depends(get_db), user=Depends(current_user)):
        def count(model):
            return session.scalar(select(func.count()).select_from(model)) or 0
        status_counts = dict(session.execute(
            select(IntegrationJob.status, func.count()).group_by(IntegrationJob.status)).all())
        revenue = session.scalar(select(func.sum(Order.total_paise)).where(
            Order.status.in_(["invoiced", "fulfilled"]))) or 0
        reserved = session.scalar(select(func.sum(Product.stock_reserved))) or 0
        available = session.scalar(select(func.sum(Product.stock_on_hand - Product.stock_reserved))) or 0
        low_stock = session.scalar(select(func.count()).select_from(Product).where(
            Product.stock_on_hand - Product.stock_reserved <= Product.reorder_point)) or 0
        return {
            "order_count": count(Order), "customer_count": count(Customer),
            "product_count": count(Product), "invoiced_total_paise": revenue,
            "reserved_units": reserved, "available_units": available,
            "low_stock_count": low_stock, "integration_counts": status_counts,
        }

    def require_demo():
        if not settings.demo_mode:
            raise HTTPException(404, "Not found")

    @app.put("/api/demo/billing", dependencies=[Depends(require_demo)])
    def billing_control(data: DemoControlInput, session=Depends(get_db), user=Depends(admin_user)):
        try:
            with httpx.Client(timeout=5.0, trust_env=False) as client:
                response = client.put(
                    settings.billing_url + "/api/demo/control", json=data.model_dump(),
                    headers={"X-Service-Key": settings.billing_service_key},
                )
            response.raise_for_status()
        except httpx.HTTPError:
            raise HTTPException(502, "Billing service is unavailable") from None
        record(session, user.name, "demo.billing_mode", "billing", mode=data.mode)
        session.commit()
        return response.json()

    @app.post("/api/demo/process-next", dependencies=[Depends(require_demo)])
    def process_next(request: Request, user=Depends(admin_user)):
        return process_one(app.state.session_factory, settings, sender=request.app.state.billing_sender)

    return app


app = create_app()
