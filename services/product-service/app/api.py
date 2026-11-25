import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app import services
from app.business_metrics import PRODUCTS_CREATED, STOCK_OPERATIONS
from app.cache import ProductCache
from app.dependencies import get_cache, get_db, require_admin, require_internal_or_admin
from app.models import Product
from app.schemas import ProductCreate, ProductOut, ProductPage, ProductUpdate, StockChange, StockChangeResult

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/products", tags=["products"])


def _not_found(product_id: int) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Product {product_id} not found")


@router.get("", response_model=ProductPage)
def list_products(
    page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)
) -> ProductPage:
    items, total = services.list_products(db, page, size)
    return ProductPage(items=[ProductOut.model_validate(p) for p in items], total=total, page=page, size=size)


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db), cache: ProductCache = Depends(get_cache)):
    cached = cache.get(product_id)
    if cached is not None:
        return Response(content=cached, media_type="application/json", headers={"X-Cache": "HIT"})
    try:
        product = services.get_product(db, product_id)
    except services.ProductNotFound as exc:
        raise _not_found(product_id) from exc
    payload = ProductOut.model_validate(product).model_dump_json()
    cache.set(product_id, payload)
    return Response(content=payload, media_type="application/json", headers={"X-Cache": "MISS"})


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_admin)])
def create_product(body: ProductCreate, db: Session = Depends(get_db)) -> Product:
    try:
        product = services.create_product(db, body)
    except services.DuplicateSku as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="SKU already exists") from exc
    PRODUCTS_CREATED.inc()
    logger.info("product created", extra={"product_id": product.id, "sku": product.sku})
    return product


@router.put("/{product_id}", response_model=ProductOut, dependencies=[Depends(require_admin)])
def update_product(
    product_id: int, body: ProductUpdate, db: Session = Depends(get_db), cache: ProductCache = Depends(get_cache)
) -> Product:
    try:
        product = services.update_product(db, product_id, body)
    except services.ProductNotFound as exc:
        raise _not_found(product_id) from exc
    cache.invalidate(product_id)
    return product


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin)])
def delete_product(product_id: int, db: Session = Depends(get_db), cache: ProductCache = Depends(get_cache)) -> None:
    try:
        services.delete_product(db, product_id)
    except services.ProductNotFound as exc:
        raise _not_found(product_id) from exc
    cache.invalidate(product_id)


@router.post("/{product_id}/reserve", response_model=StockChangeResult)
def reserve(
    product_id: int,
    body: StockChange,
    db: Session = Depends(get_db),
    cache: ProductCache = Depends(get_cache),
    caller: str = Depends(require_internal_or_admin),
) -> StockChangeResult:
    try:
        product = services.reserve_stock(db, product_id, body.quantity)
    except services.ProductNotFound as exc:
        STOCK_OPERATIONS.labels("reserve", "not_found").inc()
        raise _not_found(product_id) from exc
    except services.InsufficientStock as exc:
        STOCK_OPERATIONS.labels("reserve", "insufficient").inc()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Insufficient stock") from exc
    cache.invalidate(product_id)
    STOCK_OPERATIONS.labels("reserve", "success").inc()
    logger.info("stock reserved", extra={"product_id": product_id, "quantity": body.quantity, "caller": caller})
    return StockChangeResult(
        product_id=product.id,
        name=product.name,
        price=product.price,
        quantity=body.quantity,
        remaining_stock=product.stock,
    )


@router.post("/{product_id}/release", response_model=StockChangeResult)
def release(
    product_id: int,
    body: StockChange,
    db: Session = Depends(get_db),
    cache: ProductCache = Depends(get_cache),
    caller: str = Depends(require_internal_or_admin),
) -> StockChangeResult:
    try:
        product = services.release_stock(db, product_id, body.quantity)
    except services.ProductNotFound as exc:
        STOCK_OPERATIONS.labels("release", "not_found").inc()
        raise _not_found(product_id) from exc
    cache.invalidate(product_id)
    STOCK_OPERATIONS.labels("release", "success").inc()
    logger.info("stock released", extra={"product_id": product_id, "quantity": body.quantity, "caller": caller})
    return StockChangeResult(
        product_id=product.id,
        name=product.name,
        price=product.price,
        quantity=body.quantity,
        remaining_stock=product.stock,
    )
