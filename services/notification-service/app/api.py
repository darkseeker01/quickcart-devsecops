from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import services
from app.common.security import CurrentUser
from app.dependencies import current_user, get_db
from app.models import Notification
from app.schemas import NotificationOut

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    limit: int = Query(50, ge=1, le=200),
    user: CurrentUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> list[Notification]:
    return services.list_notifications(db, user.id, limit)
