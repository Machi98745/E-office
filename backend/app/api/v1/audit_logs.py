from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.user import User, UserRole
from app.schemas.audit_log import AuditLogListResponse, AuditLogResponse
from app.services import audit_service

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


@router.get("", response_model=AuditLogListResponse, status_code=status.HTTP_200_OK)
def get_audit_logs(
    actor_id: UUID | None = Query(default=None),
    action: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AuditLogListResponse:
    items, total = audit_service.list_audit_logs(
        db,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        limit=limit,
        offset=offset,
    )
    return AuditLogListResponse(
        items=[
            AuditLogResponse(
                id=item.id,
                actor_id=item.actor_id,
                actor_name=item.actor.full_name if item.actor else None,
                actor_email=item.actor.email if item.actor else None,
                action=item.action,
                entity_type=item.entity_type,
                entity_id=item.entity_id,
                old_values=item.old_values,
                new_values=item.new_values,
                ip_address=item.ip_address,
                user_agent=item.user_agent,
                created_at=item.created_at,
            )
            for item in items
        ],
        total=total,
        limit=limit,
        offset=offset,
    )
