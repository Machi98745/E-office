from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.leave import LeaveStatus
from app.schemas.user import UserDirectoryItem


class LeaveTypeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    max_days_per_year: int
    requires_document: bool


class LeaveBalanceItem(BaseModel):
    leave_type: LeaveTypeResponse
    year: int
    max_days_per_year: int
    used_days: float
    pending_days: float
    remaining_days: float


class LeaveCreateRequest(BaseModel):
    leave_type_id: UUID
    start_date: date
    end_date: date
    total_days: Decimal | None = Field(default=None, gt=0)
    reason: str = Field(min_length=1, max_length=2000)
    attachment_url: str | None = None

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Reason must not be blank")
        return cleaned

    @model_validator(mode="after")
    def validate_dates(self) -> "LeaveCreateRequest":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be greater than or equal to start_date")
        return self


class LeaveDecisionRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    comment: str | None = Field(default=None, max_length=1000)


class LeaveRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    leave_type_id: UUID
    start_date: date
    end_date: date
    total_days: float
    reason: str
    attachment_url: str | None = None
    status: LeaveStatus
    approver_id: UUID | None = None
    approver_comment: str | None = None
    decided_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    employee: UserDirectoryItem | None = None
    leave_type: LeaveTypeResponse | None = None
    approver: UserDirectoryItem | None = None
