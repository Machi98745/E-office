from datetime import date
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import utc_now
from app.models.leave import LeaveRequest, LeaveStatus, LeaveType
from app.models.user import User, UserRole
from app.schemas.leave import (
    LeaveBalanceItem,
    LeaveCreateRequest,
    LeaveDecisionRequest,
    LeaveTypeResponse,
)
from app.services.audit_service import record_audit_log


def _leave_query():
    return select(LeaveRequest).options(
        selectinload(LeaveRequest.employee).selectinload(User.department),
        selectinload(LeaveRequest.leave_type),
        selectinload(LeaveRequest.approver).selectinload(User.department),
    )


def _load_leave(db: Session, leave_id: UUID) -> LeaveRequest:
    leave = db.execute(_leave_query().where(LeaveRequest.id == leave_id)).scalar_one_or_none()
    if leave is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Leave request not found",
        )
    return leave


def _leave_snapshot(leave: LeaveRequest) -> dict:
    return {
        "employee_id": leave.employee_id,
        "leave_type_id": leave.leave_type_id,
        "start_date": leave.start_date,
        "end_date": leave.end_date,
        "total_days": leave.total_days,
        "status": leave.status,
        "approver_id": leave.approver_id,
        "approver_comment": leave.approver_comment,
    }


def list_leave_types(db: Session) -> list[LeaveType]:
    return list(db.execute(select(LeaveType).order_by(LeaveType.code.asc())).scalars())


def get_leave_balances(
    db: Session,
    current_user: User,
    *,
    year: int | None = None,
) -> list[LeaveBalanceItem]:
    target_year = year or utc_now().year
    year_start = date(target_year, 1, 1)
    year_end = date(target_year, 12, 31)

    leave_types = list_leave_types(db)
    requests = list(
        db.execute(
            select(LeaveRequest).where(
                LeaveRequest.employee_id == current_user.id,
                LeaveRequest.start_date >= year_start,
                LeaveRequest.start_date <= year_end,
                LeaveRequest.status.in_([LeaveStatus.APPROVED.value, LeaveStatus.PENDING.value]),
            )
        ).scalars()
    )

    used_by_type: dict[UUID, Decimal] = {}
    pending_by_type: dict[UUID, Decimal] = {}
    for req in requests:
        days = Decimal(req.total_days)
        if req.status == LeaveStatus.APPROVED.value:
            used_by_type[req.leave_type_id] = used_by_type.get(req.leave_type_id, Decimal(0)) + days
        elif req.status == LeaveStatus.PENDING.value:
            pending_by_type[req.leave_type_id] = (
                pending_by_type.get(req.leave_type_id, Decimal(0)) + days
            )

    balances: list[LeaveBalanceItem] = []
    for lt in leave_types:
        used = used_by_type.get(lt.id, Decimal(0))
        pending = pending_by_type.get(lt.id, Decimal(0))
        remaining = max(Decimal(0), Decimal(lt.max_days_per_year) - used - pending)
        balances.append(
            LeaveBalanceItem(
                leave_type=LeaveTypeResponse.model_validate(lt),
                year=target_year,
                max_days_per_year=lt.max_days_per_year,
                used_days=float(used),
                pending_days=float(pending),
                remaining_days=float(remaining),
            )
        )
    return balances


def list_leaves(
    db: Session,
    current_user: User,
    *,
    leave_status: LeaveStatus | None = None,
    scope: str | None = None,
) -> list[LeaveRequest]:
    normalized_scope = (scope or "all").strip().lower()
    stmt = _leave_query()

    if current_user.role == UserRole.STAFF.value or normalized_scope == "mine":
        stmt = stmt.where(LeaveRequest.employee_id == current_user.id)
    elif current_user.role == UserRole.MANAGER.value:
        team_clauses = [
            User.id == current_user.id,
            User.manager_id == current_user.id,
        ]
        if current_user.department_id is not None:
            team_clauses.append(User.department_id == current_user.department_id)
        team_user_ids = list(db.execute(select(User.id).where(or_(*team_clauses))).scalars())
        stmt = stmt.where(LeaveRequest.employee_id.in_(team_user_ids))

    if leave_status is not None:
        stmt = stmt.where(LeaveRequest.status == leave_status.value)

    return list(db.execute(stmt.order_by(LeaveRequest.created_at.desc())).scalars())


def create_leave_request(
    db: Session,
    current_user: User,
    payload: LeaveCreateRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> LeaveRequest:
    if payload.end_date < payload.start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End date must be on or after start date",
        )

    leave_type = db.get(LeaveType, payload.leave_type_id)
    if leave_type is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Leave type not found",
        )

    computed_days = Decimal((payload.end_date - payload.start_date).days + 1)
    total_days = payload.total_days if payload.total_days is not None else computed_days
    if total_days <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="total_days must be greater than 0",
        )

    # Check overlapping PENDING / APPROVED requests for this employee
    overlap = db.execute(
        select(LeaveRequest).where(
            LeaveRequest.employee_id == current_user.id,
            LeaveRequest.status.in_([LeaveStatus.PENDING.value, LeaveStatus.APPROVED.value]),
            LeaveRequest.start_date <= payload.end_date,
            LeaveRequest.end_date >= payload.start_date,
        )
    ).scalar_one_or_none()
    if overlap is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Leave dates overlap with an existing pending or approved leave request",
        )

    # Check annual leave balance quota
    balances = get_leave_balances(db, current_user, year=payload.start_date.year)
    type_balance = next((b for b in balances if b.leave_type.id == leave_type.id), None)
    if type_balance is not None and Decimal(str(type_balance.remaining_days)) < total_days:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient {leave_type.name} balance "
                f"(remaining {type_balance.remaining_days} day(s), requested {float(total_days)} day(s))"
            ),
        )

    leave = LeaveRequest(
        employee_id=current_user.id,
        leave_type_id=leave_type.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        total_days=total_days,
        reason=payload.reason,
        attachment_url=payload.attachment_url.strip() if payload.attachment_url else None,
        status=LeaveStatus.PENDING.value,
    )
    db.add(leave)
    db.flush()

    record_audit_log(
        db,
        actor_id=current_user.id,
        action="LEAVE_CREATED",
        entity_type="leave_request",
        entity_id=leave.id,
        new_values={
            **_leave_snapshot(leave),
            "leave_type_code": leave_type.code,
        },
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return _load_leave(db, leave.id)


def decide_leave_request(
    db: Session,
    current_user: User,
    leave_id: UUID,
    payload: LeaveDecisionRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> LeaveRequest:
    if current_user.role not in (UserRole.ADMIN.value, UserRole.MANAGER.value):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Manager or Admin can approve or reject leave requests",
        )

    leave = _load_leave(db, leave_id)

    if current_user.role == UserRole.MANAGER.value:
        if leave.employee_id == current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Manager cannot approve or reject their own leave request",
            )
        employee = leave.employee
        in_scope = employee is not None and (
            employee.manager_id == current_user.id
            or (
                current_user.department_id is not None
                and employee.department_id == current_user.department_id
            )
        )
        if not in_scope:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Manager can only decide leave requests within their team or department",
            )

    if leave.status != LeaveStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Leave request has already been {leave.status.lower()}",
        )

    old_snapshot = _leave_snapshot(leave)
    leave.status = payload.decision
    leave.approver_id = current_user.id
    leave.approver_comment = payload.comment.strip() if payload.comment else None
    leave.decided_at = utc_now()
    db.flush()

    action_name = (
        "LEAVE_APPROVED"
        if payload.decision == LeaveStatus.APPROVED.value
        else "LEAVE_REJECTED"
    )
    record_audit_log(
        db,
        actor_id=current_user.id,
        action=action_name,
        entity_type="leave_request",
        entity_id=leave.id,
        old_values=old_snapshot,
        new_values=_leave_snapshot(leave),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return _load_leave(db, leave.id)


def cancel_leave_request(
    db: Session,
    current_user: User,
    leave_id: UUID,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> LeaveRequest:
    leave = _load_leave(db, leave_id)
    if leave.employee_id != current_user.id and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the leave owner or Admin can cancel this leave request",
        )
    if leave.status != LeaveStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending leave requests can be cancelled",
        )

    old_snapshot = _leave_snapshot(leave)
    leave.status = LeaveStatus.CANCELLED.value
    db.flush()

    record_audit_log(
        db,
        actor_id=current_user.id,
        action="LEAVE_CANCELLED",
        entity_type="leave_request",
        entity_id=leave.id,
        old_values=old_snapshot,
        new_values=_leave_snapshot(leave),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return _load_leave(db, leave.id)
