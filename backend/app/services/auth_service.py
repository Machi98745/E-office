from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.security import (
    create_access_token,
    ensure_utc,
    generate_refresh_token,
    get_refresh_token_expiry,
    hash_password,
    hash_refresh_token,
    utc_now,
    verify_password,
)
from app.models.department import Department
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest
from app.schemas.user import UserResponse
from app.services.audit_service import record_audit_log


def _issue_token_pair(db: Session, user: User) -> tuple[str, str]:
    access_token = create_access_token(subject=str(user.id), role=user.role)
    raw_refresh = generate_refresh_token()
    token_row = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh),
        expires_at=get_refresh_token_expiry(),
    )
    db.add(token_row)
    return access_token, raw_refresh


def _load_user_with_department(db: Session, user_id) -> User | None:
    stmt = (
        select(User)
        .options(selectinload(User.department))
        .where(User.id == user_id)
    )
    return db.execute(stmt).scalar_one_or_none()


def register_user(
    db: Session,
    payload: RegisterRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuthResponse:
    email = payload.email.strip().lower()
    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    if payload.department_id is not None:
        department = db.get(Department, payload.department_id)
        if department is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Department not found",
            )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role=UserRole.STAFF.value,  # Public registration ALWAYS assigns STAFF
        department_id=payload.department_id,
        is_active=True,
    )
    db.add(user)
    db.flush()

    access_token, raw_refresh = _issue_token_pair(db, user)
    record_audit_log(
        db,
        actor_id=user.id,
        action="AUTH_REGISTER",
        entity_type="user",
        entity_id=user.id,
        new_values={
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "department_id": user.department_id,
        },
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()

    hydrated = _load_user_with_department(db, user.id) or user
    return AuthResponse(
        user=UserResponse.model_validate(hydrated),
        access_token=access_token,
        refresh_token=raw_refresh,
        token_type="bearer",
    )


def login_user(
    db: Session,
    payload: LoginRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuthResponse:
    email = payload.email.strip().lower()
    user = db.execute(
        select(User).options(selectinload(User.department)).where(User.email == email)
    ).scalar_one_or_none()

    if user is None or not verify_password(payload.password, user.password_hash):
        record_audit_log(
            db,
            actor_id=user.id if user else None,
            action="AUTH_LOGIN_FAILED",
            entity_type="user",
            entity_id=user.id if user else None,
            new_values={"email": email, "reason": "invalid_credentials"},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        record_audit_log(
            db,
            actor_id=user.id,
            action="AUTH_LOGIN_FAILED",
            entity_type="user",
            entity_id=user.id,
            new_values={"email": email, "reason": "inactive_account"},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    access_token, raw_refresh = _issue_token_pair(db, user)
    record_audit_log(
        db,
        actor_id=user.id,
        action="AUTH_LOGIN",
        entity_type="user",
        entity_id=user.id,
        new_values={"email": user.email, "role": user.role},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()

    return AuthResponse(
        user=UserResponse.model_validate(user),
        access_token=access_token,
        refresh_token=raw_refresh,
        token_type="bearer",
    )


def refresh_access_token(
    db: Session,
    raw_refresh_token: str,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuthResponse:
    token_hash = hash_refresh_token(raw_refresh_token)
    token_row = db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).scalar_one_or_none()

    if token_row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )
    if token_row.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked",
        )
    if ensure_utc(token_row.expires_at) <= utc_now():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired",
        )

    user = _load_user_with_department(db, token_row.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    # Rotate refresh token: revoke the used token and issue a fresh pair
    token_row.revoked_at = utc_now()
    access_token, new_refresh = _issue_token_pair(db, user)
    db.commit()

    return AuthResponse(
        user=UserResponse.model_validate(user),
        access_token=access_token,
        refresh_token=new_refresh,
        token_type="bearer",
    )


def logout_user(
    db: Session,
    *,
    current_user: User | None,
    raw_refresh_token: str | None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    if current_user is None and not raw_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication or refresh_token is required to log out",
        )

    now = utc_now()
    actor_id = current_user.id if current_user is not None else None

    if raw_refresh_token:
        token_hash = hash_refresh_token(raw_refresh_token)
        token_row = db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        ).scalar_one_or_none()
        if token_row is not None:
            if (
                current_user is None
                or token_row.user_id == current_user.id
                or current_user.role == UserRole.ADMIN.value
            ):
                if token_row.revoked_at is None:
                    token_row.revoked_at = now
                if actor_id is None:
                    actor_id = token_row.user_id
    elif current_user is not None:
        active_tokens = list(
            db.execute(
                select(RefreshToken).where(
                    RefreshToken.user_id == current_user.id,
                    RefreshToken.revoked_at.is_(None),
                )
            ).scalars()
        )
        for token_row in active_tokens:
            token_row.revoked_at = now

    record_audit_log(
        db,
        actor_id=actor_id,
        action="AUTH_LOGOUT",
        entity_type="user",
        entity_id=actor_id,
        new_values={"revoked": True},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
