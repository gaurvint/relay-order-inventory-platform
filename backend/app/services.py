import hashlib
import json
import uuid

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from .db import utcnow
from .models import AuditLog, Customer, IntegrationJob, Order, OrderItem, Product


def fingerprint(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def record(session, actor, action, entity_id, **details):
    session.add(AuditLog(actor=actor, action=action, entity_id=entity_id, details=details))


def product_json(product):
    return {
        "id": product.id, "sku": product.sku, "name": product.name,
        "category": product.category, "unit_price_paise": product.unit_price_paise,
        "stock_on_hand": product.stock_on_hand, "stock_reserved": product.stock_reserved,
        "available": product.stock_on_hand - product.stock_reserved,
        "reorder_point": product.reorder_point,
    }


def customer_json(customer):
    return {"id": customer.id, "name": customer.name, "email": customer.email, "company": customer.company}


def order_json(order):
    return {
        "id": order.id, "number": order.number, "status": order.status,
        "customer": customer_json(order.customer), "total_paise": order.total_paise,
        "currency": order.currency, "notes": order.notes, "invoice_id": order.invoice_id,
        "created_at": order.created_at,
        "items": [{
            "product_id": x.product_id, "product_name": x.product_name,
            "sku": x.sku, "quantity": x.quantity, "unit_price_paise": x.unit_price_paise,
        } for x in order.items],
    }


def check_replay(existing, request_hash):
    if existing.request_hash != request_hash:
        raise HTTPException(409, "This request key was already used for a different order")
    return existing, True


def create_order(session, user, data, request_key):
    canonical = data.model_dump()
    canonical["items"] = sorted(canonical["items"], key=lambda x: x["product_id"])
    request_hash = fingerprint(canonical)
    existing = session.scalar(select(Order).where(
        Order.created_by == user.id, Order.request_key == request_key))
    if existing:
        return check_replay(existing, request_hash)

    try:
        customer = session.get(Customer, data.customer_id)
        if not customer:
            raise HTTPException(404, "Customer not found")
        order = Order(
            id=str(uuid.uuid4()), number="ORD-" + uuid.uuid4().hex[:12].upper(),
            customer_id=customer.id, created_by=user.id, request_key=request_key,
            request_hash=request_hash, total_paise=0, notes=data.notes, status="confirmed",
        )
        items = []
        # Deterministic lock order reduces deadlock risk for multi-product orders.
        for line in sorted(data.items, key=lambda x: x.product_id):
            changed = session.execute(update(Product).where(
                Product.id == line.product_id,
                Product.stock_on_hand - Product.stock_reserved >= line.quantity,
            ).values(stock_reserved=Product.stock_reserved + line.quantity))
            if changed.rowcount != 1:
                raise HTTPException(409, "Product unavailable or insufficient stock; no stock was reserved")
            product = session.get(Product, line.product_id)
            item = OrderItem(
                product_id=product.id, product_name=product.name, sku=product.sku,
                quantity=line.quantity, unit_price_paise=product.unit_price_paise,
            )
            items.append(item)
        order.items = items
        order.total_paise = sum(x.quantity * x.unit_price_paise for x in items)
        session.add(order)
        session.flush()
        # The pending job is a transactional outbox entry: same commit as stock + order.
        session.add(IntegrationJob(order_id=order.id, payload={
            "order_id": order.id, "order_number": order.number,
            "customer_name": customer.company, "currency": "INR",
            "total_paise": order.total_paise,
            "items": [{
                "product_id": x.product_id, "product_name": x.product_name,
                "quantity": x.quantity, "unit_price_paise": x.unit_price_paise,
            } for x in items],
        }))
        record(session, user.name, "order.created", order.id, number=order.number,
               total_paise=order.total_paise)
        session.commit()
        session.refresh(order)
        return order, False
    except (IntegrityError, HTTPException) as error:
        session.rollback()
        # A concurrent identical request may have committed while this request waited.
        existing = session.scalar(select(Order).where(
            Order.created_by == user.id, Order.request_key == request_key))
        if existing:
            return check_replay(existing, request_hash)
        if isinstance(error, HTTPException):
            raise
        raise HTTPException(409, "Order conflict; refresh and try again") from None


def fulfil_order(session, user, order_id):
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    if order.status == "fulfilled":
        return order
    changed = session.execute(update(Order).where(
        Order.id == order_id, Order.status == "invoiced"
    ).values(status="fulfilled"))
    if changed.rowcount != 1:
        session.rollback()
        raise HTTPException(409, "Only invoiced orders can be fulfilled")
    for item in sorted(order.items, key=lambda x: x.product_id):
        changed = session.execute(update(Product).where(
            Product.id == item.product_id,
            Product.stock_reserved >= item.quantity,
            Product.stock_on_hand >= item.quantity,
        ).values(
            stock_reserved=Product.stock_reserved - item.quantity,
            stock_on_hand=Product.stock_on_hand - item.quantity,
        ))
        if changed.rowcount != 1:
            session.rollback()
            raise HTTPException(409, "Stock changed; fulfilment was rolled back")
    record(session, user.name, "order.fulfilled", order.id, number=order.number)
    session.commit()
    session.refresh(order)
    return order


def retry_job(session, user, job_id):
    changed = session.execute(update(IntegrationJob).where(
        IntegrationJob.id == job_id,
        IntegrationJob.status.in_(["failed", "retrying"]),
    ).values(status="pending", attempts=0, next_attempt_at=utcnow(),
             lease_token=None, locked_until=None, last_error=None, updated_at=utcnow()))
    if changed.rowcount != 1:
        session.rollback()
        raise HTTPException(409, "Only failed or retrying jobs can be retried")
    record(session, user.name, "integration.retried", job_id)
    session.commit()
