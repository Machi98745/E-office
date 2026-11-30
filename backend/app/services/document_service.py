from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session, selectinload

from app.core.security import utc_now
from app.models.department import Department
from app.models.document import (
    Document,
    DocumentConfidentiality,
    DocumentEndorsement,
    DocumentPriority,
    DocumentRecipient,
    DocumentSequence,
    DocumentStatus,
    DocumentType,
    EndorsementAction,
    RecipientStatus,
)
from app.models.user import User, UserRole
from app.schemas.document import (
    DocumentCreate,
    DocumentEndorsementActionRequest,
    DocumentEndorsementResponse,
    DocumentRecipientActionRequest,
    DocumentRecipientResponse,
    DocumentResponse,
    DocumentSendRequest,
    DocumentStatusUpdateRequest,
    DocumentUpdate,
)
from app.schemas.user import DepartmentResponse, UserDirectoryItem
from app.services.audit_service import record_audit_log

_DOC_PREFIX_MAP = {
    DocumentType.INCOMING.value: "รับ",
    DocumentType.OUTGOING.value: "ส่ง",
    DocumentType.INTERNAL.value: "ภายใน",
}

_DEPT_OFFICIAL_BOOK_PREFIX = {
    "PRES": "อว 6601.01",
    "FENG": "อว 6601.02",
    "FSCI": "อว 6601.03",
    "REG": "อว 6601.04",
    "FIN": "อว 6601.05",
    "OIT": "อว 6601.06",
}


def _document_query():
    return select(Document).options(
        selectinload(Document.sender).selectinload(User.department),
        selectinload(Document.from_department),
        selectinload(Document.to_department),
        selectinload(Document.recipients)
        .selectinload(DocumentRecipient.recipient_user)
        .selectinload(User.department),
        selectinload(Document.endorsements)
        .selectinload(DocumentEndorsement.signer)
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


def serialize_document(doc: Document) -> DocumentResponse:
    endorsements = sorted(doc.endorsements, key=lambda e: e.step_order)
    return DocumentResponse(
        id=doc.id,
        doc_number=doc.doc_number,
        official_book_no=doc.official_book_no,
        doc_type=DocumentType(doc.doc_type),
        title=doc.title,
        description=doc.description,
        priority=DocumentPriority(doc.priority),
        confidentiality=DocumentConfidentiality(doc.confidentiality),
        status=DocumentStatus(doc.status),
        file_url=doc.file_url,
        sender_id=doc.sender_id,
        from_department_id=doc.from_department_id,
        to_department_id=doc.to_department_id,
        external_org=doc.external_org,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        sender=UserDirectoryItem.model_validate(doc.sender) if doc.sender else None,
        from_department=(
            DepartmentResponse.model_validate(doc.from_department)
            if doc.from_department
            else None
        ),
        to_department=(
            DepartmentResponse.model_validate(doc.to_department) if doc.to_department else None
        ),
        recipients=[DocumentRecipientResponse.model_validate(r) for r in doc.recipients],
        endorsements=[
            DocumentEndorsementResponse(
                id=e.id,
                document_id=e.document_id,
                step_order=e.step_order,
                signer_id=e.signer_id,
                signer_name=e.signer.full_name if e.signer else None,
                signer_title=e.signer_title or (e.signer.job_title if e.signer else None),
                signer_role=UserRole(e.signer.role) if e.signer else None,
                action=EndorsementAction(e.action),
                comment=e.comment,
                acted_at=e.acted_at,
                created_at=e.created_at,
            )
            for e in endorsements
        ],
    )


def _doc_snapshot(doc: Document) -> dict:
    return {
        "doc_number": doc.doc_number,
        "official_book_no": doc.official_book_no,
        "doc_type": doc.doc_type,
        "title": doc.title,
        "priority": doc.priority,
        "confidentiality": doc.confidentiality,
        "status": doc.status,
        "from_department_id": doc.from_department_id,
        "to_department_id": doc.to_department_id,
        "external_org": doc.external_org,
        "file_url": doc.file_url,
    }


def generate_next_document_number(db: Session, doc_type: str, year: int) -> str:
    normalized_type = doc_type.strip().upper()
    prefix = _DOC_PREFIX_MAP.get(normalized_type)
    if prefix is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid document type: {doc_type}",
        )

    be_year = year + 543 if year < 2400 else year

    bind = db.get_bind()
    dialect_name = bind.dialect.name if bind is not None else ""

    if dialect_name == "postgresql":
        result = db.execute(
            text("SELECT next_document_number(:doc_type, :year)"),
            {"doc_type": normalized_type, "year": be_year},
        ).scalar_one()
        return str(result)

    # SQLite-compatible atomic update inside the current transaction
    seq = db.execute(
        select(DocumentSequence).where(
            DocumentSequence.doc_type == normalized_type,
            DocumentSequence.year == be_year,
        )
    ).scalar_one_or_none()
    if seq is None:
        seq = DocumentSequence(doc_type=normalized_type, year=be_year, last_number=1)
        db.add(seq)
        db.flush()
        next_num = 1
    else:
        seq.last_number += 1
        db.flush()
        next_num = seq.last_number

    return f"{prefix}-{be_year}-{next_num:04d}"


def _build_default_official_book_no(
    db: Session,
    doc_type: str,
    doc_number: str,
    from_department_id: UUID | None,
) -> str | None:
    if doc_type == DocumentType.INCOMING.value:
        return None
    seq_tail = doc_number.rsplit("-", 1)[-1]
    dept_prefix = "อว 6601"
    if from_department_id is not None:
        dept = db.get(Department, from_department_id)
        if dept is not None:
            dept_prefix = _DEPT_OFFICIAL_BOOK_PREFIX.get(dept.code.upper(), f"อว 6601.{dept.code.upper()}")
    return f"{dept_prefix}/{seq_tail}"


def _validate_department(db: Session, dept_id: UUID | None, label: str) -> None:
    if dept_id is not None and db.get(Department, dept_id) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{label} not found",
        )


def _validate_active_users(db: Session, user_ids: list[UUID], label: str) -> list[User]:
    deduped = list(dict.fromkeys(user_ids))
    if not deduped:
        return []
    users_by_id = {
        u.id: u
        for u in db.execute(
            select(User).where(User.id.in_(deduped), User.is_active.is_(True))
        ).scalars()
    }
    missing = [uid for uid in deduped if uid not in users_by_id]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"One or more selected {label} were not found or are inactive",
        )
    return [users_by_id[uid] for uid in deduped]


def list_documents(
    db: Session,
    *,
    doc_type: DocumentType | None = None,
    doc_status: DocumentStatus | None = None,
    priority: DocumentPriority | None = None,
    confidentiality: DocumentConfidentiality | None = None,
    q: str | None = None,
) -> list[Document]:
    stmt = _document_query()
    if doc_type is not None:
        stmt = stmt.where(Document.doc_type == doc_type.value)
    if doc_status is not None:
        stmt = stmt.where(Document.status == doc_status.value)
    if priority is not None:
        stmt = stmt.where(Document.priority == priority.value)
    if confidentiality is not None:
        stmt = stmt.where(Document.confidentiality == confidentiality.value)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Document.doc_number.ilike(pattern),
                Document.official_book_no.ilike(pattern),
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
    recipient_users = _validate_active_users(db, payload.recipient_user_ids, "recipients")
    endorser_users = _validate_active_users(db, payload.endorser_user_ids, "endorsers")

    doc_number = generate_next_document_number(db, payload.doc_type.value, utc_now().year)
    official_book_no = (
        payload.official_book_no.strip()
        if payload.official_book_no and payload.official_book_no.strip()
        else _build_default_official_book_no(db, payload.doc_type.value, doc_number, from_dept_id)
    )

    resolved_status = payload.status
    if endorser_users and payload.status != DocumentStatus.DRAFT.value:
        resolved_status = DocumentStatus.PENDING_APPROVAL.value

    doc = Document(
        doc_number=doc_number,
        official_book_no=official_book_no,
        doc_type=payload.doc_type.value,
        title=payload.title,
        description=payload.description.strip() if payload.description else None,
        priority=payload.priority.value,
        confidentiality=payload.confidentiality.value,
        status=resolved_status,
        file_url=payload.file_url.strip() if payload.file_url else None,
        sender_id=current_user.id,
        from_department_id=from_dept_id,
        to_department_id=payload.to_department_id,
        external_org=payload.external_org.strip() if payload.external_org else None,
    )
    db.add(doc)
    db.flush()

    for recipient in recipient_users:
        db.add(
            DocumentRecipient(
                document_id=doc.id,
                recipient_user_id=recipient.id,
                status=RecipientStatus.PENDING.value,
            )
        )

    for idx, signer in enumerate(endorser_users, start=1):
        db.add(
            DocumentEndorsement(
                document_id=doc.id,
                step_order=idx,
                signer_id=signer.id,
                signer_title=signer.job_title,
                action=EndorsementAction.PENDING.value,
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
            "recipient_count": len(recipient_users),
            "endorsement_steps": len(endorser_users),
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
        elif field_name == "confidentiality":
            if value is None:
                continue
            setattr(
                doc,
                "confidentiality",
                value.value if isinstance(value, DocumentConfidentiality) else str(value),
            )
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
    new_recipients = _validate_active_users(db, payload.recipient_user_ids, "recipients")
    added_count = 0
    for recipient in new_recipients:
        if recipient.id not in existing_recipient_ids:
            db.add(
                DocumentRecipient(
                    document_id=doc.id,
                    recipient_user_id=recipient.id,
                    status=RecipientStatus.PENDING.value,
                )
            )
            added_count += 1

    has_pending_endorsements = any(
        e.action == EndorsementAction.PENDING.value for e in doc.endorsements
    )
    doc.status = (
        DocumentStatus.PENDING_APPROVAL.value
        if has_pending_endorsements
        else DocumentStatus.SENT.value
    )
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
        valid_forward_users = _validate_active_users(db, payload.forward_to_user_ids, "recipients")
        for user_obj in valid_forward_users:
            if user_obj.id not in existing_ids:
                new_rec = DocumentRecipient(
                    document_id=doc.id,
                    recipient_user_id=user_obj.id,
                    status=RecipientStatus.PENDING.value,
                )
                db.add(new_rec)
                doc.recipients.append(new_rec)
                existing_ids.add(user_obj.id)
                forwarded_added += 1

    has_pending_endorsements = any(
        e.action == EndorsementAction.PENDING.value for e in doc.endorsements
    )
    if not has_pending_endorsements:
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


def act_on_endorsement(
    db: Session,
    current_user: User,
    doc_id: UUID,
    step_id: UUID,
    payload: DocumentEndorsementActionRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Document:
    doc = _load_document(db, doc_id)
    ordered_steps = sorted(doc.endorsements, key=lambda e: e.step_order)
    step = next((e for e in ordered_steps if e.id == step_id), None)
    if step is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Endorsement step not found for this document",
        )

    if step.signer_id != current_user.id and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the designated signer for this step or Admin can take action",
        )

    if step.action != EndorsementAction.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Endorsement step {step.step_order} has already been processed ({step.action})",
        )

    # Sequential order guard: every earlier step must already be ENDORSED or APPROVED
    for earlier in ordered_steps:
        if earlier.step_order < step.step_order and earlier.action not in (
            EndorsementAction.ENDORSED.value,
            EndorsementAction.APPROVED.value,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot skip endorsement step {earlier.step_order}; previous step must be completed first",
            )

    old_values = {
        "step_order": step.step_order,
        "step_action": step.action,
        "document_status": doc.status,
    }

    step.action = payload.action
    step.comment = payload.comment.strip() if payload.comment else None
    step.acted_at = utc_now()

    if payload.action == EndorsementAction.ENDORSED.value:
        doc.status = DocumentStatus.PENDING_APPROVAL.value
        audit_action = "DOC_ENDORSED"
    elif payload.action == EndorsementAction.APPROVED.value:
        doc.status = DocumentStatus.COMPLETED.value
        audit_action = "DOC_APPROVED"
    elif payload.action == EndorsementAction.REJECTED.value:
        doc.status = DocumentStatus.REJECTED.value
        audit_action = "DOC_REJECTED"
    else:  # RETURNED
        doc.status = DocumentStatus.DRAFT.value
        audit_action = "DOC_RETURNED"

    db.flush()
    record_audit_log(
        db,
        actor_id=current_user.id,
        action=audit_action,
        entity_type="document",
        entity_id=doc.id,
        old_values=old_values,
        new_values={
            "doc_number": doc.doc_number,
            "step_order": step.step_order,
            "step_action": step.action,
            "document_status": doc.status,
            "comment": step.comment,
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
