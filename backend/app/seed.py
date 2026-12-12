from sqlalchemy import select

from .config import Settings
from .db import Base, make_engine, make_session_factory
from .models import Customer, Product, User
from .schemas import OrderInput
from .security import passwords
from .services import create_order

PRODUCTS = [
    ("KEY-001", "Mechanical Keyboard", "Peripherals", 449900, 64, 12),
    ("HUB-002", "USB-C Multiport Hub", "Accessories", 249900, 110, 20),
    ("STD-003", "Aluminium Laptop Stand", "Workspace", 179900, 38, 10),
    ("MON-004", '27" QHD Monitor', "Displays", 1899900, 24, 5),
    ("MSE-005", "Wireless Mouse", "Peripherals", 129900, 8, 10),
    ("CAB-006", "Braided USB-C Cable", "Accessories", 59900, 180, 25),
]
CUSTOMERS = [
    ("Mira Shah", "mira@northstar.example", "Northstar Labs"),
    ("Arjun Mehta", "arjun@forma.example", "Studio Forma"),
    ("Dev Rao", "dev@beacon.example", "Beacon Retail"),
]


def seed_demo(factory):
    with factory() as session:
        for email, name, password, role in [
            ("admin@relay.example", "Gaurvint Verma", "DemoAdmin123!", "admin"),
            ("staff@relay.example", "Operations Staff", "DemoStaff123!", "staff"),
        ]:
            if not session.scalar(select(User).where(User.email == email)):
                session.add(User(email=email, name=name, password_hash=passwords.hash(password), role=role))
        for sku, name, category, price, stock, reorder in PRODUCTS:
            if not session.scalar(select(Product).where(Product.sku == sku)):
                session.add(Product(sku=sku, name=name, category=category, unit_price_paise=price,
                                    stock_on_hand=stock, reorder_point=reorder))
        for name, email, company in CUSTOMERS:
            if not session.scalar(select(Customer).where(Customer.email == email)):
                session.add(Customer(name=name, email=email, company=company))
        session.commit()
        admin = session.scalar(select(User).where(User.email == "admin@relay.example"))
        products = {x.sku: x for x in session.scalars(select(Product))}
        customers = [
            session.scalar(select(Customer).where(Customer.email == email))
            for _, email, _ in CUSTOMERS
        ]
        for index, (sku, qty) in enumerate([("KEY-001", 3), ("HUB-002", 5), ("STD-003", 2)]):
            data = OrderInput(customer_id=customers[index].id, items=[
                {"product_id": products[sku].id, "quantity": qty},
            ], notes="Sample order created by the repeatable demo seed.")
            create_order(session, admin, data, f"demo-seed-order-{index + 1:04d}")


def main():
    settings = Settings.from_env()
    if not settings.demo_mode:
        raise SystemExit("Demo seeding is disabled when DEMO_MODE=false")
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    seed_demo(make_session_factory(engine))
    print("Demo data ready. Admin: admin@relay.example / DemoAdmin123!")
    print("Staff: staff@relay.example / DemoStaff123!")


if __name__ == "__main__":
    main()
