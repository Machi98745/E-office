from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import hash_password
from app.models.department import Department
from app.models.user import User, UserRole
from app.schemas.user import DepartmentCreate, UserCreate, UserUpdate
from app.services.audit_service import record_audit_log


def _user_snapshot(user: User) -> dict:
    return {
        "email": user.email,
        "full_name": user.full_name,
        "job_title": user.job_title,
        "role": user.role,
        "department_id": user.department_id,
        "manager_id": user.manager_id,
        "is_active": user.is_active,
    }


def _can_manager_view(manager: User, target: User) -> bool:
    if target.id == manager.id:
        return True
    if target.manager_id == manager.id:
        return True
    if manager.department_id is not None and target.department_id == manager.department_id:
        return True
    return False


def list_user_directory(db: Session) -> list[User]:
    stmt = (
        select(User)
        .options(selectinload(User.department))
        .where(User.is_active.is_(True))
        .order_by(User.full_name.asc())
    )
    return list(db.execute(stmt).scalars())


def list_users(
    db: Session,
    current_user: User,
    *,
    role: UserRole | None = None,
    department_id: UUID | None = None,
    is_active: bool | None = None,
) -> list[User]:
    if current_user.role == UserRole.STAFF.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff users are not permitted to list users",
        )

    stmt = select(User).options(selectinload(User.department))

    if current_user.role == UserRole.MANAGER.value:
        scope_clauses = [
            User.id == current_user.id,
            User.manager_id == current_user.id,
        ]
        if current_user.department_id is not None:
            scope_clauses.append(User.department_id == current_user.department_id)
        stmt = stmt.where(or_(*scope_clauses))

    if role is not None:
        stmt = stmt.where(User.role == role.value)
    if department_id is not None:
        stmt = stmt.where(User.department_id == department_id)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)

    return list(db.execute(stmt.order_by(User.created_at.asc())).scalars())


def get_user_by_id(db: Session, current_user: User, user_id: UUID) -> User:
    target = db.execute(
        select(User).options(selectinload(User.department)).where(User.id == user_id)
    ).scalar_one_or_none()
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if current_user.role == UserRole.ADMIN.value:
        return target
    if target.id == current_user.id:
        return target
    if current_user.role == UserRole.MANAGER.value and _can_manager_view(current_user, target):
        return target

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Insufficient permissions to view this user",
    )


def create_user(
    db: Session,
    current_user: User,
    payload: UserCreate,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> User:
    email = payload.email.strip().lower()
    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    if payload.department_id is not None:
        if db.get(Department, payload.department_id) is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Department not found",
            )

    if payload.manager_id is not None:
        if db.get(User, payload.manager_id) is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Manager user not found",
            )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        job_title=payload.job_title,
        role=payload.role.value,
        department_id=payload.department_id,
        manager_id=payload.manager_id,
        is_active=payload.is_active,
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db,
        actor_id=current_user.id,
        action="USER_CREATED",
        entity_type="user",
        entity_id=user.id,
        new_values=_user_snapshot(user),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()

    return (
        db.execute(select(User).options(selectinload(User.department)).where(User.id == user.id))
        .scalar_one()
    )


def update_user(
    db: Session,
    current_user: User,
    user_id: UUID,
    payload: UserUpdate,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> User:
    target = db.execute(
        select(User).options(selectinload(User.department)).where(User.id == user_id)
    ).scalar_one_or_none()
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    updates = payload.model_dump(exclude_unset=True)

    # Prevent Admin from accidentally deactivating or demoting themselves
    if target.id == current_user.id:
        if updates.get("is_active") is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Admin cannot deactivate their own account",
            )
        if "role" in updates and updates["role"] is not None:
            new_role = (
                updates["role"].value
                if isinstance(updates["role"], UserRole)
                else str(updates["role"])
            )
            if new_role != UserRole.ADMIN.value:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Admin cannot demote their own role",
                )

    if "department_id" in updates and updates["department_id"] is not None:
        if db.get(Department, updates["department_id"]) is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Department not found",
            )

    if "manager_id" in updates and updates["manager_id"] is not None:
        if updates["manager_id"] == target.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User cannot be assigned as their own manager",
            )
        if db.get(User, updates["manager_id"]) is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Manager user not found",
            )

    old_snapshot = _user_snapshot(target)

    for field_name, value in updates.items():
        if field_name == "role" and value is not None:
            setattr(target, "role", value.value if isinstance(value, UserRole) else str(value))
        elif field_name in {"full_name", "is_active", "role"} and value is None:
            continue
        else:
            setattr(target, field_name, value)

    db.flush()
    new_snapshot = _user_snapshot(target)

    record_audit_log(
        db,
        actor_id=current_user.id,
        action="USER_UPDATED",
        entity_type="user",
        entity_id=target.id,
        old_values=old_snapshot,
        new_values=new_snapshot,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()

    return (
        db.execute(select(User).options(selectinload(User.department)).where(User.id == target.id))
        .scalar_one()
    )


def list_departments(db: Session) -> list[Department]:
    return list(db.execute(select(Department).order_by(Department.code.asc())).scalars())


def create_department(
    db: Session,
    current_user: User,
    payload: DepartmentCreate,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Department:
    existing = db.execute(
        select(Department).where(Department.code == payload.code)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Department code '{payload.code}' already exists",
        )

    department = Department(code=payload.code, name=payload.name)
    db.add(department)
    db.flush()

    record_audit_log(
        db,
        actor_id=current_user.id,
        action="DEPARTMENT_CREATED",
        entity_type="department",
        entity_id=department.id,
        new_values={"code": department.code, "name": department.name},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(department)
    return department
