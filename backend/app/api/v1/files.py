from pathlib import Path
import re
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_client_metadata, get_current_user
from app.models.user import User
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/files", tags=["Files"])

_STORED_NAME_RE = re.compile(r"^[a-f0-9-]+\.(pdf|png|jpg|jpeg)$")

_ALLOWED_EXTENSIONS: dict[str, tuple[str, tuple[bytes, ...]]] = {
    ".pdf": ("application/pdf", (b"%PDF-",)),
    ".png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
    ".jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
}


class FileUploadResponse(BaseModel):
    file_url: str
    original_name: str
    content_type: str
    size: int


def _upload_root() -> Path:
    root = Path(settings.UPLOAD_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


@router.post("/upload", response_model=FileUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileUploadResponse:
    original_name = Path(file.filename or "attachment").name
    ext = Path(original_name).suffix.lower()
    if ext not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Allowed formats: PDF, PNG, JPG, JPEG",
        )

    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES
    content = await file.read(max_bytes + 1)
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB",
        )

    media_type, magic_prefixes = _ALLOWED_EXTENSIONS[ext]
    if not any(content.startswith(prefix) for prefix in magic_prefixes):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match its extension (invalid file signature)",
        )

    stored_name = f"{uuid.uuid4()}{ext}"
    target_path = _upload_root() / stored_name
    target_path.write_bytes(content)

    file_url = f"{settings.API_V1_PREFIX}/files/{stored_name}"
    ip_address, user_agent = get_client_metadata(request)
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="FILE_UPLOADED",
        entity_type="file",
        new_values={
            "stored_name": stored_name,
            "original_name": original_name,
            "content_type": media_type,
            "size": len(content),
        },
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()

    return FileUploadResponse(
        file_url=file_url,
        original_name=original_name,
        content_type=media_type,
        size=len(content),
    )


@router.get("/{stored_name}", status_code=status.HTTP_200_OK)
def get_uploaded_file(
    stored_name: str,
    _current_user: User = Depends(get_current_user),
) -> FileResponse:
    if not _STORED_NAME_RE.match(stored_name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file name",
        )

    root = _upload_root()
    candidate = (root / stored_name).resolve()
    if candidate.parent != root or not candidate.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    ext = candidate.suffix.lower()
    media_type = _ALLOWED_EXTENSIONS[ext][0]
    return FileResponse(
        path=candidate,
        media_type=media_type,
        headers={
            "Content-Disposition": f'inline; filename="{stored_name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
