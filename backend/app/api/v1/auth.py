from fastapi import APIRouter, Body, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_client_metadata, get_current_user, get_optional_current_user
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
)
from app.schemas.common import MessageResponse
from app.schemas.user import UserResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthResponse:
    ip_address, user_agent = get_client_metadata(request)
    return auth_service.register_user(
        db,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )


@router.post("/login", response_model=AuthResponse, status_code=status.HTTP_200_OK)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthResponse:
    ip_address, user_agent = get_client_metadata(request)
    return auth_service.login_user(
        db,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )


@router.post("/refresh", response_model=AuthResponse, status_code=status.HTTP_200_OK)
def refresh(
    payload: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthResponse:
    ip_address, user_agent = get_client_metadata(request)
    return auth_service.refresh_access_token(
        db,
        payload.refresh_token,
        ip_address=ip_address,
        user_agent=user_agent,
    )


@router.post("/logout", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def logout(
    request: Request,
    payload: LogoutRequest | None = Body(default=None),
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    ip_address, user_agent = get_client_metadata(request)
    raw_refresh = payload.refresh_token if payload is not None else None
    auth_service.logout_user(
        db,
        current_user=current_user,
        raw_refresh_token=raw_refresh,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return MessageResponse(message="Logged out successfully")


@router.get("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    hydrated = (
        db.execute(
            select(User)
            .options(selectinload(User.department))
            .where(User.id == current_user.id)
        ).scalar_one_or_none()
        or current_user
    )
    return UserResponse.model_validate(hydrated)
