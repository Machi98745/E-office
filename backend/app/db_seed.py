"""Idempotent database seed script for departments, leave types, meeting rooms, and demo users.

Run with:
    python -m app.db_seed
"""

from __future__ import annotations

import logging
import time

from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.booking import MeetingRoom
from app.models.department import Department
from app.models.leave import LeaveType
from app.models.user import User, UserRole

logger = logging.getLogger(__name__)

DEFAULT_DEPARTMENTS = [
    ("IT", "Information Technology"),
    ("ENG", "Engineering"),
    ("HR", "Human Resources"),
    ("FIN", "Finance & Accounting"),
]

DEFAULT_LEAVE_TYPES = [
    ("ANNUAL", "Annual Leave", 10, False),
    ("SICK", "Sick Leave", 30, True),
    ("PERSONAL", "Personal Leave", 6, False),
]

DEFAULT_MEETING_ROOMS = [
    (
        "MR-A",
        "Conference Room A",
        "Building 1, Floor 3",
        12,
        ["Projector", "Whiteboard", "Video Conferencing"],
    ),
    (
        "MR-B",
        "Meeting Room B",
        "Building 1, Floor 3",
        6,
        ["TV Display", "Whiteboard"],
    ),
    (
        "MR-C",
        "Executive Boardroom",
        "Building 1, Floor 5",
        20,
        ["4K Projector", "Video Conferencing", "Audio System"],
    ),
]


def seed_database(db: Session) -> dict[str, int]:
    """Seed reference data and demo users idempotently. Returns counts of newly created rows."""
    created_counts = {
        "departments": 0,
        "leave_types": 0,
        "meeting_rooms": 0,
        "users": 0,
    }

    departments_by_code: dict[str, Department] = {}
    for code, name in DEFAULT_DEPARTMENTS:
        dept = db.execute(select(Department).where(Department.code == code)).scalar_one_or_none()
        if dept is None:
            dept = Department(code=code, name=name)
            db.add(dept)
            db.flush()
            created_counts["departments"] += 1
        departments_by_code[code] = dept

    for code, name, max_days, requires_doc in DEFAULT_LEAVE_TYPES:
        leave_type = db.execute(select(LeaveType).where(LeaveType.code == code)).scalar_one_or_none()
        if leave_type is None:
            db.add(
                LeaveType(
                    code=code,
                    name=name,
                    max_days_per_year=max_days,
                    requires_document=requires_doc,
                )
            )
            created_counts["leave_types"] += 1

    for code, name, location, capacity, equipment in DEFAULT_MEETING_ROOMS:
        room = db.execute(select(MeetingRoom).where(MeetingRoom.code == code)).scalar_one_or_none()
        if room is None:
            db.add(
                MeetingRoom(
                    code=code,
                    name=name,
                    location=location,
                    capacity=capacity,
                    equipment=equipment,
                    is_active=True,
                )
            )
            created_counts["meeting_rooms"] += 1

    # Demo Users (with real bcrypt password hashes)
    admin = db.execute(
        select(User).where(User.email == "admin@eoffice.local")
    ).scalar_one_or_none()
    if admin is None:
        admin = User(
            email="admin@eoffice.local",
            password_hash=hash_password("Admin1234!"),
            full_name="System Administrator",
            role=UserRole.ADMIN.value,
            department_id=departments_by_code["IT"].id,
            is_active=True,
        )
        db.add(admin)
        db.flush()
        created_counts["users"] += 1

    manager = db.execute(
        select(User).where(User.email == "manager@eoffice.local")
    ).scalar_one_or_none()
    if manager is None:
        manager = User(
            email="manager@eoffice.local",
            password_hash=hash_password("Manager1234!"),
            full_name="Engineering Manager",
            role=UserRole.MANAGER.value,
            department_id=departments_by_code["ENG"].id,
            is_active=True,
        )
        db.add(manager)
        db.flush()
        created_counts["users"] += 1

    staff = db.execute(
        select(User).where(User.email == "staff@eoffice.local")
    ).scalar_one_or_none()
    if staff is None:
        staff = User(
            email="staff@eoffice.local",
            password_hash=hash_password("Staff1234!"),
            full_name="Engineering Staff",
            role=UserRole.STAFF.value,
            department_id=departments_by_code["ENG"].id,
            manager_id=manager.id,
            is_active=True,
        )
        db.add(staff)
        db.flush()
        created_counts["users"] += 1

    db.commit()
    return created_counts


def run_seed(retries: int = 10, delay_seconds: float = 2.0, create_tables: bool = False) -> None:
    for attempt in range(1, retries + 1):
        try:
            if create_tables:
                Base.metadata.create_all(bind=engine)
            with SessionLocal() as db:
                counts = seed_database(db)
            logger.info("Database seed completed: %s", counts)
            print(f"Database seed completed: {counts}")
            return
        except OperationalError as exc:
            if attempt == retries:
                raise
            logger.warning(
                "Database not ready (attempt %s/%s): %s. Retrying in %.1fs...",
                attempt,
                retries,
                exc,
                delay_seconds,
            )
            time.sleep(delay_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_seed()
