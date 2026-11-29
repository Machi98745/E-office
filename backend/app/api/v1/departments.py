from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_client_metadata, get_current_user, require_roles
from app.models.user import User, UserRole
from app.schemas.user import DepartmentCreate, DepartmentResponse
from app.services import user_service

router = APIRouter(prefix="/departments", tags=["Departments"])


@router.get("", response_model=list[DepartmentResponse], status_code=status.HTTP_200_OK)
def list_departments(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DepartmentResponse]:
    departments = user_service.list_departments(db)
    return [DepartmentResponse.model_validate(dept) for dept in departments]


@router.post("", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> DepartmentResponse:
    ip_address, user_agent = get_client_metadata(request)
    dept = user_service.create_department(
        db,
        current_user,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return DepartmentResponse.model_validate(dept)
