from pydantic import BaseModel


class DashboardSummaryResponse(BaseModel):
    departments_count: int
    users_count: int
    active_users_count: int
    documents_count: int
    pending_endorsements_count: int
    pending_leaves_count: int
    my_leaves_count: int
    active_rooms_count: int
    upcoming_bookings_count: int
    audit_logs_count: int | None = None
