from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Login(Input):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class CustomerInput(Input):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    company: str = Field(min_length=2, max_length=120)


class ProductInput(Input):
    sku: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=120)
    category: str = Field(min_length=2, max_length=60)
    unit_price_paise: int = Field(gt=0, le=100_000_000)
    stock_on_hand: int = Field(ge=0, le=1_000_000)
    reorder_point: int = Field(default=10, ge=0, le=1_000_000)


class StockAdjustment(Input):
    delta: int = Field(ge=-1_000_000, le=1_000_000)
    reason: str = Field(min_length=3, max_length=200)

    @model_validator(mode="after")
    def nonzero(self):
        if self.delta == 0:
            raise ValueError("Stock adjustment cannot be zero")
        return self


class OrderLine(Input):
    product_id: str = Field(min_length=1, max_length=36)
    quantity: int = Field(gt=0, le=10000)


class OrderInput(Input):
    customer_id: str = Field(min_length=1, max_length=36)
    items: list[OrderLine] = Field(min_length=1, max_length=50)
    notes: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def unique_products(self):
        if len({item.product_id for item in self.items}) != len(self.items):
            raise ValueError("Each product must appear only once")
        return self


class InvoiceLine(Input):
    product_id: str = Field(min_length=1, max_length=36)
    product_name: str = Field(min_length=1, max_length=120)
    quantity: int = Field(gt=0, le=10000)
    unit_price_paise: int = Field(gt=0, le=100_000_000)


class InvoiceInput(Input):
    order_id: str = Field(min_length=1, max_length=36)
    order_number: str = Field(min_length=1, max_length=30)
    customer_name: str = Field(min_length=1, max_length=120)
    currency: Literal["INR"] = "INR"
    total_paise: int = Field(gt=0)
    items: list[InvoiceLine] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def correct_total(self):
        if self.total_paise != sum(x.quantity * x.unit_price_paise for x in self.items):
            raise ValueError("Invoice total does not match its line items")
        return self


class DemoControlInput(Input):
    mode: Literal["normal", "fail_next", "lose_response_next"]
