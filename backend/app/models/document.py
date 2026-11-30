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
    VERY_URGENT = "VERY_URGENT"
    CRITICAL = "CRITICAL"


class DocumentConfidentiality(str, Enum):
    NORMAL = "NORMAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    SECRET = "SECRET"


class DocumentStatus(str, Enum):
    DRAFT = "DRAFT"
    SENT = "SENT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    RECEIVED = "RECEIVED"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    ARCHIVED = "ARCHIVED"


class RecipientStatus(str, Enum):
    PENDING = "PENDING"
    READ = "READ"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    FORWARDED = "FORWARDED"


class EndorsementAction(str, Enum):
    PENDING = "PENDING"
    ENDORSED = "ENDORSED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    RETURNED = "RETURNED"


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
            "priority IN ('NORMAL', 'URGENT', 'VERY_URGENT', 'CRITICAL')",
            name="chk_documents_priority",
        ),
        CheckConstraint(
            "confidentiality IN ('NORMAL', 'CONFIDENTIAL', 'SECRET')",
            name="chk_documents_confidentiality",
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'SENT', 'PENDING_APPROVAL', 'RECEIVED', 'COMPLETED', 'REJECTED', 'ARCHIVED')",
            name="chk_documents_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    doc_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    official_book_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    doc_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=DocumentPriority.NORMAL.value,
    )
    confidentiality: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=DocumentConfidentiality.NORMAL.value,
    )
    status: Mapped[str] = mapped_column(
        String(30),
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
    endorsements = relationship(
        "DocumentEndorsement",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentEndorsement.step_order.asc()",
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


class DocumentEndorsement(Base):
    __tablename__ = "document_endorsements"
    __table_args__ = (
        CheckConstraint("step_order >= 1", name="chk_document_endorsements_step_order"),
        CheckConstraint(
            "action IN ('PENDING', 'ENDORSED', 'APPROVED', 'REJECTED', 'RETURNED')",
            name="chk_document_endorsements_action",
        ),
        UniqueConstraint("document_id", "step_order", name="uq_document_endorsements_doc_step"),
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
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    signer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    signer_title: Mapped[str | None] = mapped_column(String(150), nullable=True)
    action: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=EndorsementAction.PENDING.value,
        index=True,
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    acted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    document = relationship("Document", back_populates="endorsements")
    signer = relationship("User", foreign_keys=[signer_id])
