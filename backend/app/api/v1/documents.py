from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_client_metadata, get_current_user
from app.models.document import DocumentPriority, DocumentStatus, DocumentType
from app.models.user import User
from app.schemas.document import (
    DocumentCreate,
    DocumentRecipientActionRequest,
    DocumentResponse,
    DocumentSendRequest,
    DocumentStatusUpdateRequest,
    DocumentUpdate,
)
from app.services import document_service

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.get("", response_model=list[DocumentResponse], status_code=status.HTTP_200_OK)
def list_documents(
    doc_type: DocumentType | None = Query(default=None),
    doc_status: DocumentStatus | None = Query(default=None, alias="status"),
    priority: DocumentPriority | None = Query(default=None),
    q: str | None = Query(default=None),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DocumentResponse]:
    docs = document_service.list_documents(
        db,
        doc_type=doc_type,
        doc_status=doc_status,
        priority=priority,
        q=q,
    )
    return [DocumentResponse.model_validate(d) for d in docs]


@router.get("/{doc_id}", response_model=DocumentResponse, status_code=status.HTTP_200_OK)
def get_document(
    doc_id: UUID,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    doc = document_service.get_document(db, doc_id)
    return DocumentResponse.model_validate(doc)


@router.post("", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def create_document(
    payload: DocumentCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    ip_address, user_agent = get_client_metadata(request)
    doc = document_service.create_document(
        db,
        current_user,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return DocumentResponse.model_validate(doc)


@router.patch("/{doc_id}", response_model=DocumentResponse, status_code=status.HTTP_200_OK)
def update_document(
    doc_id: UUID,
    payload: DocumentUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    ip_address, user_agent = get_client_metadata(request)
    doc = document_service.update_document(
        db,
        current_user,
        doc_id,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return DocumentResponse.model_validate(doc)


@router.post("/{doc_id}/send", response_model=DocumentResponse, status_code=status.HTTP_200_OK)
def send_document(
    doc_id: UUID,
    request: Request,
    payload: DocumentSendRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    ip_address, user_agent = get_client_metadata(request)
    doc = document_service.send_document(
        db,
        current_user,
        doc_id,
        payload or DocumentSendRequest(),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return DocumentResponse.model_validate(doc)


@router.post(
    "/{doc_id}/recipients/action",
    response_model=DocumentResponse,
    status_code=status.HTTP_200_OK,
)
def recipient_action(
    doc_id: UUID,
    payload: DocumentRecipientActionRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    ip_address, user_agent = get_client_metadata(request)
    doc = document_service.recipient_action(
        db,
        current_user,
        doc_id,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return DocumentResponse.model_validate(doc)


@router.post("/{doc_id}/status", response_model=DocumentResponse, status_code=status.HTTP_200_OK)
def update_document_status(
    doc_id: UUID,
    payload: DocumentStatusUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    ip_address, user_agent = get_client_metadata(request)
    doc = document_service.update_document_status(
        db,
        current_user,
        doc_id,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return DocumentResponse.model_validate(doc)
