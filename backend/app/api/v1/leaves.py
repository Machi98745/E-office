from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_client_metadata, get_current_user, require_roles
from app.models.leave import LeaveStatus
from app.models.user import User, UserRole
from app.schemas.leave import (
    LeaveBalanceItem,
    LeaveCreateRequest,
    LeaveDecisionRequest,
    LeaveRequestResponse,
    LeaveTypeResponse,
)
from app.services import leave_service

router = APIRouter(prefix="/leaves", tags=["Leave Requests"])


@router.get("/types", response_model=list[LeaveTypeResponse], status_code=status.HTTP_200_OK)
def list_leave_types(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LeaveTypeResponse]:
    leave_types = leave_service.list_leave_types(db)
    return [LeaveTypeResponse.model_validate(lt) for lt in leave_types]


@router.get("/balances", response_model=list[LeaveBalanceItem], status_code=status.HTTP_200_OK)
def get_leave_balances(
    year: int | None = Query(default=None, ge=2000, le=9999),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LeaveBalanceItem]:
    return leave_service.get_leave_balances(db, current_user, year=year)


@router.get("", response_model=list[LeaveRequestResponse], status_code=status.HTTP_200_OK)
def list_leaves(
    leave_status: LeaveStatus | None = Query(default=None, alias="status"),
    scope: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LeaveRequestResponse]:
    leaves = leave_service.list_leaves(
        db,
        current_user,
        leave_status=leave_status,
        scope=scope,
    )
    return [LeaveRequestResponse.model_validate(item) for item in leaves]


@router.post("", response_model=LeaveRequestResponse, status_code=status.HTTP_201_CREATED)
def create_leave(
    payload: LeaveCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeaveRequestResponse:
    ip_address, user_agent = get_client_metadata(request)
    created = leave_service.create_leave_request(
        db,
        current_user,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return LeaveRequestResponse.model_validate(created)


@router.post(
    "/{leave_id}/decision",
    response_model=LeaveRequestResponse,
    status_code=status.HTTP_200_OK,
)
def decide_leave(
    leave_id: UUID,
    payload: LeaveDecisionRequest,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> LeaveRequestResponse:
    ip_address, user_agent = get_client_metadata(request)
    updated = leave_service.decide_leave_request(
        db,
        current_user,
        leave_id,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return LeaveRequestResponse.model_validate(updated)


@router.post(
    "/{leave_id}/cancel",
    response_model=LeaveRequestResponse,
    status_code=status.HTTP_200_OK,
)
def cancel_leave(
    leave_id: UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeaveRequestResponse:
    ip_address, user_agent = get_client_metadata(request)
    updated = leave_service.cancel_leave_request(
        db,
        current_user,
        leave_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return LeaveRequestResponse.model_validate(updated)
