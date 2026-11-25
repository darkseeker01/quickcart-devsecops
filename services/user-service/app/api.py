import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import services
from app.business_metrics import LOGINS, USERS_REGISTERED
from app.common.security import CurrentUser
from app.dependencies import current_user, get_db, settings
from app.models import User
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/auth/register", response_model=UserOut, status_code=status.HTTP_201_CREATED, tags=["auth"])
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> User:
    try:
        user = services.register_user(db, body.email, body.password, body.full_name, rounds=settings.bcrypt_rounds)
    except services.EmailAlreadyRegistered as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered") from exc
    USERS_REGISTERED.inc()
    logger.info("user registered", extra={"user_id": user.id})
    return user


@router.post("/auth/login", response_model=TokenResponse, tags=["auth"])
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        user = services.authenticate(db, body.email, body.password)
    except services.InvalidCredentials as exc:
        LOGINS.labels("failure").inc()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password") from exc
    LOGINS.labels("success").inc()
    token = services.create_access_token(user, settings.jwt_secret, settings.jwt_expire_minutes)
    logger.info("user logged in", extra={"user_id": user.id})
    return TokenResponse(access_token=token, expires_in=settings.jwt_expire_minutes * 60)


@router.get("/users/me", response_model=UserOut, tags=["users"])
def me(user: CurrentUser = Depends(current_user), db: Session = Depends(get_db)) -> User:
    db_user = db.get(User, user.id)
    if db_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return db_user
