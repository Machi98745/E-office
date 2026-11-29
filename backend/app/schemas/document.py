from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.document import (
    DocumentPriority,
    DocumentStatus,
    DocumentType,
    RecipientStatus,
)
from app.schemas.user import DepartmentResponse, UserDirectoryItem


class DocumentCreate(BaseModel):
    doc_type: DocumentType
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    priority: DocumentPriority = DocumentPriority.NORMAL
    status: Literal["DRAFT", "SENT"] = "SENT"
    from_department_id: UUID | None = None
    to_department_id: UUID | None = None
    external_org: str | None = Field(default=None, max_length=255)
    file_url: str | None = None
    recipient_user_ids: list[UUID] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Document title must not be blank")
        return cleaned


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    priority: DocumentPriority | None = None
    from_department_id: UUID | None = None
    to_department_id: UUID | None = None
    external_org: str | None = Field(default=None, max_length=255)
    file_url: str | None = None

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Document title must not be blank")
        return cleaned


class DocumentSendRequest(BaseModel):
    recipient_user_ids: list[UUID] = Field(default_factory=list)


class DocumentRecipientActionRequest(BaseModel):
    action: Literal["READ", "ACKNOWLEDGED", "FORWARDED"]
    note: str | None = None
    forward_to_user_ids: list[UUID] = Field(default_factory=list)
    recipient_user_id: UUID | None = None


class DocumentStatusUpdateRequest(BaseModel):
    status: Literal["SENT", "RECEIVED", "COMPLETED", "ARCHIVED"]


class DocumentRecipientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    recipient_user_id: UUID
    status: RecipientStatus
    note: str | None = None
    action_at: datetime | None = None
    created_at: datetime
    recipient_user: UserDirectoryItem | None = None


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    doc_number: str
    doc_type: DocumentType
    title: str
    description: str | None = None
    priority: DocumentPriority
    status: DocumentStatus
    file_url: str | None = None
    sender_id: UUID
    from_department_id: UUID | None = None
    to_department_id: UUID | None = None
    external_org: str | None = None
    created_at: datetime
    updated_at: datetime
    sender: UserDirectoryItem | None = None
    from_department: DepartmentResponse | None = None
    to_department: DepartmentResponse | None = None
    recipients: list[DocumentRecipientResponse] = Field(default_factory=list)
