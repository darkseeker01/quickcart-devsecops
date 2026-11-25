from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import services
from app.common.security import CurrentUser
from app.dependencies import current_user, get_db
from app.models import Payment
from app.schemas import PaymentOut

router = APIRouter(prefix="/payments", tags=["payments"])


@router.get("/{order_id}", response_model=PaymentOut)
def get_payment(order_id: int, user: CurrentUser = Depends(current_user), db: Session = Depends(get_db)) -> Payment:
    payment = services.get_payment_by_order(db, order_id)
    if payment is None or (payment.user_id != user.id and not user.is_admin):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
    return payment
