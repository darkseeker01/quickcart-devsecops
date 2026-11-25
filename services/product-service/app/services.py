"""Product business logic. Stock changes use a single conditional UPDATE, so they are atomic
under concurrency without explicit locks."""

from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Product, utcnow
from app.schemas import ProductCreate, ProductUpdate


class ProductNotFound(Exception):
    pass


class InsufficientStock(Exception):
    pass


class DuplicateSku(Exception):
    pass


def list_products(db: Session, page: int, size: int) -> tuple[list[Product], int]:
    total = db.scalar(select(func.count()).select_from(Product)) or 0
    items = db.scalars(select(Product).order_by(Product.id).offset((page - 1) * size).limit(size)).all()
    return list(items), total


def get_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise ProductNotFound(product_id)
    return product


def create_product(db: Session, data: ProductCreate) -> Product:
    product = Product(**data.model_dump())
    db.add(product)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateSku(data.sku) from exc
    db.refresh(product)
    return product


def update_product(db: Session, product_id: int, data: ProductUpdate) -> Product:
    product = get_product(db, product_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product


def delete_product(db: Session, product_id: int) -> None:
    product = get_product(db, product_id)
    db.delete(product)
    db.commit()


def reserve_stock(db: Session, product_id: int, quantity: int) -> Product:
    result = db.execute(
        update(Product)
        .where(Product.id == product_id, Product.stock >= quantity)
        .values(stock=Product.stock - quantity, updated_at=utcnow())
        .execution_options(synchronize_session=False)
    )
    if result.rowcount == 0:
        db.rollback()
        get_product(db, product_id)  # raises ProductNotFound if missing
        raise InsufficientStock(product_id)
    db.commit()
    product = get_product(db, product_id)
    db.refresh(product)
    return product


def release_stock(db: Session, product_id: int, quantity: int) -> Product:
    result = db.execute(
        update(Product)
        .where(Product.id == product_id)
        .values(stock=Product.stock + quantity, updated_at=utcnow())
        .execution_options(synchronize_session=False)
    )
    if result.rowcount == 0:
        db.rollback()
        raise ProductNotFound(product_id)
    db.commit()
    product = get_product(db, product_id)
    db.refresh(product)
    return product
