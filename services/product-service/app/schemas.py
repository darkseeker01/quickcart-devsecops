from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

# Stored as NUMERIC(10,2); serialised as a JSON number for client convenience.
Money = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2), PlainSerializer(float, return_type=float)]


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    price: Money
    stock: int = Field(ge=0)


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    price: Money | None = None
    stock: int | None = Field(default=None, ge=0)


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    description: str | None
    price: Annotated[Decimal, PlainSerializer(float, return_type=float)]
    stock: int
    created_at: datetime
    updated_at: datetime


class ProductPage(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    size: int


class StockChange(BaseModel):
    quantity: int = Field(gt=0, le=1000)


class StockChangeResult(BaseModel):
    product_id: int
    name: str
    price: Annotated[Decimal, PlainSerializer(float, return_type=float)]
    quantity: int
    remaining_stock: int
