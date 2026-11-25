from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import services
from app.common.security import CurrentUser
from app.dependencies import current_user, get_db, get_product_client, get_publisher
from app.models import Order
from app.schemas import OrderCreate, OrderOut

router = APIRouter(prefix="/orders", tags=["orders"])

_REJECTION_STATUS = {
    "product_not_found": status.HTTP_404_NOT_FOUND,
    "out_of_stock": status.HTTP_409_CONFLICT,
    "upstream_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
}


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    body: OrderCreate,
    user: CurrentUser = Depends(current_user),
    db: Session = Depends(get_db),
    client=Depends(get_product_client),
    publisher=Depends(get_publisher),
) -> Order:
    try:
        return services.create_order(db, user, body.items, client, publisher)
    except services.OrderRejected as exc:
        raise HTTPException(status_code=_REJECTION_STATUS.get(exc.reason, 400), detail=exc.detail) from exc


@router.get("", response_model=list[OrderOut])
def list_orders(user: CurrentUser = Depends(current_user), db: Session = Depends(get_db)) -> list[Order]:
    return services.list_orders(db, user.id)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: int, user: CurrentUser = Depends(current_user), db: Session = Depends(get_db)) -> Order:
    try:
        return services.get_order(db, user, order_id)
    except services.OrderNotFound as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found") from exc
