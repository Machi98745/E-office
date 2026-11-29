from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session, selectinload

from app.core.security import utc_now
from app.models.department import Department
from app.models.document import (
    Document,
    DocumentPriority,
    DocumentRecipient,
    DocumentSequence,
    DocumentStatus,
    DocumentType,
    RecipientStatus,
)
from app.models.user import User, UserRole
from app.schemas.document import (
    DocumentCreate,
    DocumentRecipientActionRequest,
    DocumentSendRequest,
    DocumentStatusUpdateRequest,
    DocumentUpdate,
)
from app.services.audit_service import record_audit_log

_DOC_PREFIX_MAP = {
    DocumentType.INCOMING.value: "IN",
    DocumentType.OUTGOING.value: "OUT",
    DocumentType.INTERNAL.value: "INT",
}


def _document_query():
    return select(Document).options(
        selectinload(Document.sender).selectinload(User.department),
        selectinload(Document.from_department),
        selectinload(Document.to_department),
        selectinload(Document.recipients)
        .selectinload(DocumentRecipient.recipient_user)
        .selectinload(User.department),
    )


def _load_document(db: Session, doc_id: UUID) -> Document:
    doc = db.execute(_document_query().where(Document.id == doc_id)).scalar_one_or_none()
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )
    return doc


def _doc_snapshot(doc: Document) -> dict:
    return {
        "doc_number": doc.doc_number,
        "doc_type": doc.doc_type,
        "title": doc.title,
        "priority": doc.priority,
        "status": doc.status,
        "from_department_id": doc.from_department_id,
        "to_department_id": doc.to_department_id,
        "external_org": doc.external_org,
    }


def generate_next_document_number(db: Session, doc_type: str, year: int) -> str:
    normalized_type = doc_type.strip().upper()
    prefix = _DOC_PREFIX_MAP.get(normalized_type)
    if prefix is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid document type: {doc_type}",
        )

    bind = db.get_bind()
    dialect_name = bind.dialect.name if bind is not None else ""

    if dialect_name == "postgresql":
        result = db.execute(
            text("SELECT next_document_number(:doc_type, :year)"),
            {"doc_type": normalized_type, "year": year},
        ).scalar_one()
        return str(result)

    # SQLite-compatible atomic update inside the current transaction
    seq = db.execute(
        select(DocumentSequence).where(
            DocumentSequence.doc_type == normalized_type,
            DocumentSequence.year == year,
        )
    ).scalar_one_or_none()
    if seq is None:
        seq = DocumentSequence(doc_type=normalized_type, year=year, last_number=1)
        db.add(seq)
        db.flush()
        next_num = 1
    else:
        seq.last_number += 1
        db.flush()
        next_num = seq.last_number

    return f"{prefix}-{year}-{next_num:04d}"


def _validate_department(db: Session, dept_id: UUID | None, label: str) -> None:
    if dept_id is not None and db.get(Department, dept_id) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{label} not found",
        )


def _validate_recipient_ids(db: Session, user_ids: list[UUID]) -> list[UUID]:
    deduped = list(dict.fromkeys(user_ids))
    if not deduped:
        return []
    found = set(
        db.execute(select(User.id).where(User.id.in_(deduped), User.is_active.is_(True))).scalars()
    )
    missing = [uid for uid in deduped if uid not in found]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="One or more selected recipients were not found or are inactive",
        )
    return deduped


def list_documents(
    db: Session,
    *,
    doc_type: DocumentType | None = None,
    doc_status: DocumentStatus | None = None,
    priority: DocumentPriority | None = None,
    q: str | None = None,
) -> list[Document]:
    stmt = _document_query()
    if doc_type is not None:
        stmt = stmt.where(Document.doc_type == doc_type.value)
    if doc_status is not None:
        stmt = stmt.where(Document.status == doc_status.value)
    if priority is not None:
        stmt = stmt.where(Document.priority == priority.value)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Document.doc_number.ilike(pattern),
                Document.title.ilike(pattern),
                Document.description.ilike(pattern),
                Document.external_org.ilike(pattern),
            )
        )
    return list(db.execute(stmt.order_by(Document.created_at.desc())).scalars())


def get_document(db: Session, doc_id: UUID) -> Document:
    return _load_document(db, doc_id)


def create_document(
    db: Session,
    current_user: User,
    payload: DocumentCreate,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Document:
    from_dept_id = (
        payload.from_department_id
        if payload.from_department_id is not None
        else current_user.department_id
    )
    _validate_department(db, from_dept_id, "Source department")
    _validate_department(db, payload.to_department_id, "Destination department")
    recipient_ids = _validate_recipient_ids(db, payload.recipient_user_ids)

    year = utc_now().year
    doc_number = generate_next_document_number(db, payload.doc_type.value, year)

    doc = Document(
        doc_number=doc_number,
        doc_type=payload.doc_type.value,
        title=payload.title,
        description=payload.description.strip() if payload.description else None,
        priority=payload.priority.value,
        status=payload.status,
        file_url=payload.file_url.strip() if payload.file_url else None,
        sender_id=current_user.id,
        from_department_id=from_dept_id,
        to_department_id=payload.to_department_id,
        external_org=payload.external_org.strip() if payload.external_org else None,
    )
    db.add(doc)
    db.flush()

    for recipient_uid in recipient_ids:
        db.add(
            DocumentRecipient(
                document_id=doc.id,
                recipient_user_id=recipient_uid,
                status=RecipientStatus.PENDING.value,
            )
        )

    record_audit_log(
        db,
        actor_id=current_user.id,
        action="DOC_CREATED",
        entity_type="document",
        entity_id=doc.id,
        new_values={
            **_doc_snapshot(doc),
            "recipient_count": len(recipient_ids),
        },
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return _load_document(db, doc.id)


def update_document(
    db: Session,
    current_user: User,
    doc_id: UUID,
    payload: DocumentUpdate,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Document:
    doc = _load_document(db, doc_id)
    if doc.sender_id != current_user.id and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the document sender or Admin can update this document",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "from_department_id" in updates:
        _validate_department(db, updates["from_department_id"], "Source department")
    if "to_department_id" in updates:
        _validate_department(db, updates["to_department_id"], "Destination department")

    old_snapshot = _doc_snapshot(doc)

    for field_name, value in updates.items():
        if field_name == "priority":
            if value is None:
                continue
            setattr(doc, "priority", value.value if isinstance(value, DocumentPriority) else str(value))
        elif field_name == "title" and value is None:
            continue
        elif isinstance(value, str):
            setattr(doc, field_name, value.strip() or None)
        else:
            setattr(doc, field_name, value)

    db.flush()
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="DOC_UPDATED",
        entity_type="document",
        entity_id=doc.id,
        old_values=old_snapshot,
        new_values=_doc_snapshot(doc),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return _load_document(db, doc.id)


def send_document(
    db: Session,
    current_user: User,
    doc_id: UUID,
    payload: DocumentSendRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Document:
    doc = _load_document(db, doc_id)
    if doc.sender_id != current_user.id and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the document sender or Admin can send this document",
        )

    old_status = doc.status
    existing_recipient_ids = {r.recipient_user_id for r in doc.recipients}
    new_recipient_ids = _validate_recipient_ids(db, payload.recipient_user_ids)
    added_count = 0
    for uid in new_recipient_ids:
        if uid not in existing_recipient_ids:
            db.add(
                DocumentRecipient(
                    document_id=doc.id,
                    recipient_user_id=uid,
                    status=RecipientStatus.PENDING.value,
                )
            )
            added_count += 1

    doc.status = DocumentStatus.SENT.value
    db.flush()

    record_audit_log(
        db,
        actor_id=current_user.id,
        action="DOC_SENT",
        entity_type="document",
        entity_id=doc.id,
        old_values={"status": old_status},
        new_values={"status": doc.status, "added_recipients": added_count},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return _load_document(db, doc.id)


def recipient_action(
    db: Session,
    current_user: User,
    doc_id: UUID,
    payload: DocumentRecipientActionRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Document:
    doc = _load_document(db, doc_id)
    is_privileged = current_user.role in (UserRole.ADMIN.value, UserRole.MANAGER.value)

    target_recipient: DocumentRecipient | None = None
    if payload.recipient_user_id is not None:
        if payload.recipient_user_id != current_user.id and not is_privileged:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot act on behalf of another recipient",
            )
        target_recipient = next(
            (r for r in doc.recipients if r.recipient_user_id == payload.recipient_user_id),
            None,
        )
    else:
        target_recipient = next(
            (r for r in doc.recipients if r.recipient_user_id == current_user.id),
            None,
        )
        if target_recipient is None and is_privileged:
            # Allow Admin/Manager to attach themselves as recipient if acting on the document
            target_recipient = DocumentRecipient(
                document_id=doc.id,
                recipient_user_id=current_user.id,
                status=RecipientStatus.PENDING.value,
            )
            db.add(target_recipient)
            db.flush()
            doc.recipients.append(target_recipient)

    if target_recipient is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a designated recipient of this document",
        )

    old_recipient_status = target_recipient.status
    old_doc_status = doc.status

    target_recipient.status = payload.action
    if payload.note is not None:
        target_recipient.note = payload.note.strip() or None
    target_recipient.action_at = utc_now()

    forwarded_added = 0
    if payload.action == RecipientStatus.FORWARDED.value and payload.forward_to_user_ids:
        existing_ids = {r.recipient_user_id for r in doc.recipients}
        valid_forward_ids = _validate_recipient_ids(db, payload.forward_to_user_ids)
        for uid in valid_forward_ids:
            if uid not in existing_ids:
                new_rec = DocumentRecipient(
                    document_id=doc.id,
                    recipient_user_id=uid,
                    status=RecipientStatus.PENDING.value,
                )
                db.add(new_rec)
                doc.recipients.append(new_rec)
                existing_ids.add(uid)
                forwarded_added += 1

    # Update document status based on recipient progression
    if doc.recipients and all(
        r.status == RecipientStatus.ACKNOWLEDGED.value for r in doc.recipients
    ):
        doc.status = DocumentStatus.COMPLETED.value
    elif doc.status in (DocumentStatus.DRAFT.value, DocumentStatus.SENT.value):
        doc.status = DocumentStatus.RECEIVED.value

    db.flush()
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="DOC_RECIPIENT_ACTION",
        entity_type="document",
        entity_id=doc.id,
        old_values={"recipient_status": old_recipient_status, "document_status": old_doc_status},
        new_values={
            "recipient_user_id": target_recipient.recipient_user_id,
            "recipient_status": target_recipient.status,
            "document_status": doc.status,
            "note": target_recipient.note,
            "forwarded_count": forwarded_added,
        },
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return _load_document(db, doc.id)


def update_document_status(
    db: Session,
    current_user: User,
    doc_id: UUID,
    payload: DocumentStatusUpdateRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Document:
    doc = _load_document(db, doc_id)
    allowed = (
        doc.sender_id == current_user.id
        or current_user.role in (UserRole.ADMIN.value, UserRole.MANAGER.value)
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to change document status",
        )

    old_status = doc.status
    doc.status = payload.status
    db.flush()

    record_audit_log(
        db,
        actor_id=current_user.id,
        action="DOC_STATUS_UPDATED",
        entity_type="document",
        entity_id=doc.id,
        old_values={"status": old_status},
        new_values={"status": doc.status, "doc_number": doc.doc_number},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return _load_document(db, doc.id)
