from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator

MoneyOut = Annotated[Decimal, PlainSerializer(float, return_type=float)]


class OrderItemIn(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100)


class OrderCreate(BaseModel):
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)

    @field_validator("items")
    @classmethod
    def merge_duplicates(cls, items: list[OrderItemIn]) -> list[OrderItemIn]:
        """Combine repeated product lines so each product is reserved once."""
        merged: dict[int, int] = {}
        for item in items:
            merged[item.product_id] = merged.get(item.product_id, 0) + item.quantity
        return [OrderItemIn(product_id=pid, quantity=qty) for pid, qty in merged.items()]


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int
    product_name: str
    unit_price: MoneyOut
    quantity: int


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    status: str
    total_amount: MoneyOut
    items: list[OrderItemOut]
    created_at: datetime
    updated_at: datetime
