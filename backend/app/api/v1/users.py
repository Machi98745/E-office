from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_client_metadata, get_current_user, require_roles
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserDirectoryItem, UserResponse, UserUpdate
from app.services import user_service

router = APIRouter(prefix="/users", tags=["Users & RBAC"])


@router.get("/directory", response_model=list[UserDirectoryItem], status_code=status.HTTP_200_OK)
def get_user_directory(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserDirectoryItem]:
    users = user_service.list_user_directory(db)
    return [UserDirectoryItem.model_validate(u) for u in users]


@router.get("", response_model=list[UserResponse], status_code=status.HTTP_200_OK)
def list_users(
    role: UserRole | None = Query(default=None),
    department_id: UUID | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    users = user_service.list_users(
        db,
        current_user,
        role=role,
        department_id=department_id,
        is_active=is_active,
    )
    return [UserResponse.model_validate(u) for u in users]


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    ip_address, user_agent = get_client_metadata(request)
    created = user_service.create_user(
        db,
        current_user,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return UserResponse.model_validate(created)


@router.get("/{user_id}", response_model=UserResponse, status_code=status.HTTP_200_OK)
def get_user(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    target = user_service.get_user_by_id(db, current_user, user_id)
    return UserResponse.model_validate(target)


@router.patch("/{user_id}", response_model=UserResponse, status_code=status.HTTP_200_OK)
def update_user(
    user_id: UUID,
    payload: UserUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    ip_address, user_agent = get_client_metadata(request)
    updated = user_service.update_user(
        db,
        current_user,
        user_id,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return UserResponse.model_validate(updated)
