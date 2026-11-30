from fastapi import APIRouter, Depends, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import utc_now
from app.models.audit_log import AuditLog
from app.models.booking import BookingStatus, MeetingRoom, RoomBooking
from app.models.department import Department
from app.models.document import Document, DocumentEndorsement, DocumentStatus, EndorsementAction
from app.models.leave import LeaveRequest, LeaveStatus
from app.models.user import User, UserRole
from app.schemas.dashboard import DashboardSummaryResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _count_my_pending_endorsements(db: Session, current_user: User) -> int:
    docs = list(
        db.execute(
            select(Document)
            .options(selectinload(Document.endorsements))
            .where(Document.status == DocumentStatus.PENDING_APPROVAL.value)
        ).scalars()
    )
    pending_for_me = 0
    for doc in docs:
        ordered = sorted(doc.endorsements, key=lambda e: e.step_order)
        active_step = next(
            (e for e in ordered if e.action == EndorsementAction.PENDING.value),
            None,
        )
        if active_step is None:
            continue
        if active_step.signer_id == current_user.id:
            pending_for_me += 1
    return pending_for_me


@router.get("/summary", response_model=DashboardSummaryResponse, status_code=status.HTTP_200_OK)
def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    departments_count = int(db.execute(select(func.count(Department.id))).scalar_one())
    documents_count = int(db.execute(select(func.count(Document.id))).scalar_one())
    pending_endorsements_count = _count_my_pending_endorsements(db, current_user)
    active_rooms_count = int(
        db.execute(select(func.count(MeetingRoom.id)).where(MeetingRoom.is_active.is_(True))).scalar_one()
    )
    upcoming_bookings_count = int(
        db.execute(
            select(func.count(RoomBooking.id)).where(
                RoomBooking.status == BookingStatus.CONFIRMED.value,
                RoomBooking.end_time >= utc_now(),
            )
        ).scalar_one()
    )
    my_leaves_count = int(
        db.execute(
            select(func.count(LeaveRequest.id)).where(LeaveRequest.employee_id == current_user.id)
        ).scalar_one()
    )

    if current_user.role == UserRole.ADMIN.value:
        users_count = int(db.execute(select(func.count(User.id))).scalar_one())
        active_users_count = int(
            db.execute(select(func.count(User.id)).where(User.is_active.is_(True))).scalar_one()
        )
        pending_leaves_count = int(
            db.execute(
                select(func.count(LeaveRequest.id)).where(
                    LeaveRequest.status == LeaveStatus.PENDING.value
                )
            ).scalar_one()
        )
        audit_logs_count: int | None = int(db.execute(select(func.count(AuditLog.id))).scalar_one())
    elif current_user.role == UserRole.MANAGER.value:
        team_clauses = [
            User.id == current_user.id,
            User.manager_id == current_user.id,
        ]
        if current_user.department_id is not None:
            team_clauses.append(User.department_id == current_user.department_id)
        team_users = list(db.execute(select(User).where(or_(*team_clauses))).scalars())
        team_ids = [u.id for u in team_users]
        users_count = len(team_users)
        active_users_count = sum(1 for u in team_users if u.is_active)
        pending_leaves_count = int(
            db.execute(
                select(func.count(LeaveRequest.id)).where(
                    LeaveRequest.employee_id.in_(team_ids),
                    LeaveRequest.status == LeaveStatus.PENDING.value,
                )
            ).scalar_one()
        )
        audit_logs_count = None
    else:
        users_count = 1
        active_users_count = 1 if current_user.is_active else 0
        pending_leaves_count = int(
            db.execute(
                select(func.count(LeaveRequest.id)).where(
                    LeaveRequest.employee_id == current_user.id,
                    LeaveRequest.status == LeaveStatus.PENDING.value,
                )
            ).scalar_one()
        )
        audit_logs_count = None

    return DashboardSummaryResponse(
        departments_count=departments_count,
        users_count=users_count,
        active_users_count=active_users_count,
        documents_count=documents_count,
        pending_endorsements_count=pending_endorsements_count,
        pending_leaves_count=pending_leaves_count,
        my_leaves_count=my_leaves_count,
        active_rooms_count=active_rooms_count,
        upcoming_bookings_count=upcoming_bookings_count,
        audit_logs_count=audit_logs_count,
    )
