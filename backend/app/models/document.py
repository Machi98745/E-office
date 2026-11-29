from datetime import datetime
from enum import Enum
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utc_now


class DocumentType(str, Enum):
    INCOMING = "INCOMING"
    OUTGOING = "OUTGOING"
    INTERNAL = "INTERNAL"


class DocumentPriority(str, Enum):
    NORMAL = "NORMAL"
    URGENT = "URGENT"
    CRITICAL = "CRITICAL"


class DocumentStatus(str, Enum):
    DRAFT = "DRAFT"
    SENT = "SENT"
    RECEIVED = "RECEIVED"
    COMPLETED = "COMPLETED"
    ARCHIVED = "ARCHIVED"


class RecipientStatus(str, Enum):
    PENDING = "PENDING"
    READ = "READ"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    FORWARDED = "FORWARDED"


class DocumentSequence(Base):
    __tablename__ = "document_sequences"
    __table_args__ = (
        CheckConstraint(
            "doc_type IN ('INCOMING', 'OUTGOING', 'INTERNAL')",
            name="chk_document_sequences_doc_type",
        ),
        CheckConstraint("year >= 2000 AND year <= 9999", name="chk_document_sequences_year"),
        CheckConstraint("last_number >= 0", name="chk_document_sequences_last_num"),
        UniqueConstraint("doc_type", "year", name="uq_document_sequences_type_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    doc_type: Mapped[str] = mapped_column(String(20), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "doc_type IN ('INCOMING', 'OUTGOING', 'INTERNAL')",
            name="chk_documents_doc_type",
        ),
        CheckConstraint(
            "priority IN ('NORMAL', 'URGENT', 'CRITICAL')",
            name="chk_documents_priority",
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'SENT', 'RECEIVED', 'COMPLETED', 'ARCHIVED')",
            name="chk_documents_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    doc_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    doc_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=DocumentPriority.NORMAL.value,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=DocumentStatus.DRAFT.value,
        index=True,
    )
    file_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    sender_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    from_department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    to_department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    external_org: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )

    sender = relationship("User", foreign_keys=[sender_id])
    from_department = relationship("Department", foreign_keys=[from_department_id])
    to_department = relationship("Department", foreign_keys=[to_department_id])
    recipients = relationship(
        "DocumentRecipient",
        back_populates="document",
        cascade="all, delete-orphan",
    )


class DocumentRecipient(Base):
    __tablename__ = "document_recipients"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'READ', 'ACKNOWLEDGED', 'FORWARDED')",
            name="chk_document_recipients_status",
        ),
        UniqueConstraint("document_id", "recipient_user_id", name="uq_document_recipients_doc_user"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recipient_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=RecipientStatus.PENDING.value,
        index=True,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    action_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    document = relationship("Document", back_populates="recipients")
    recipient_user = relationship("User", foreign_keys=[recipient_user_id])
