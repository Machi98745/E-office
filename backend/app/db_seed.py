"""Idempotent database seed script for departments, leave types, meeting rooms, demo users,
and presentation demo records across all modules.

Run with:
    python -m app.db_seed
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import logging
import time as time_module

from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password, utc_now
from app.models.audit_log import AuditLog
from app.models.booking import BookingStatus, MeetingRoom, RoomBooking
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
from app.models.leave import LeaveRequest, LeaveStatus, LeaveType
from app.models.user import User, UserRole
from app.services.audit_service import record_audit_log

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


def _ensure_doc_sequence(db: Session, doc_type: str, year: int, minimum_number: int) -> None:
    seq = db.execute(
        select(DocumentSequence).where(
            DocumentSequence.doc_type == doc_type,
            DocumentSequence.year == year,
        )
    ).scalar_one_or_none()
    if seq is None:
        db.add(DocumentSequence(doc_type=doc_type, year=year, last_number=minimum_number))
    elif seq.last_number < minimum_number:
        seq.last_number = minimum_number


def seed_demo_records(db: Session) -> dict[str, int]:
    """Seed idempotent sample documents, leave requests, room bookings, and audit logs for demos."""
    counts = {
        "documents": 0,
        "leave_requests": 0,
        "room_bookings": 0,
        "audit_logs": 0,
    }

    admin = db.execute(select(User).where(User.email == "admin@eoffice.local")).scalar_one_or_none()
    manager = db.execute(select(User).where(User.email == "manager@eoffice.local")).scalar_one_or_none()
    staff = db.execute(select(User).where(User.email == "staff@eoffice.local")).scalar_one_or_none()
    if admin is None or manager is None or staff is None:
        return counts

    depts = {d.code: d for d in db.execute(select(Department)).scalars()}
    leave_types = {lt.code: lt for lt in db.execute(select(LeaveType)).scalars()}
    rooms = {r.code: r for r in db.execute(select(MeetingRoom)).scalars()}

    now = utc_now()
    seq_year = 2026

    # 1. Sample Documents (IN-2026-0001, OUT-2026-0001, INT-2026-0001)
    sample_docs = [
        {
            "doc_number": "IN-2026-0001",
            "doc_type": DocumentType.INCOMING.value,
            "title": "หนังสือเชิญประชุมความร่วมมือระบบคลาวด์ภาครัฐ",
            "description": "หนังสือรับเข้าจากหน่วยงานภายนอกเพื่อเข้าร่วมประชุมเชิงปฏิบัติการด้าน Cloud Governance",
            "priority": DocumentPriority.URGENT.value,
            "status": DocumentStatus.RECEIVED.value,
            "sender_id": admin.id,
            "from_department_id": depts["IT"].id if "IT" in depts else None,
            "to_department_id": depts["ENG"].id if "ENG" in depts else None,
            "external_org": "สำนักงานพัฒนารัฐบาลดิจิทัล",
            "recipients": [
                (manager.id, RecipientStatus.ACKNOWLEDGED.value, "รับทราบและเตรียมข้อมูลนำเสนอแล้ว", now - timedelta(hours=3)),
                (staff.id, RecipientStatus.PENDING.value, None, None),
            ],
        },
        {
            "doc_number": "OUT-2026-0001",
            "doc_type": DocumentType.OUTGOING.value,
            "title": "หนังสือส่งมอบรายงานความคืบหน้าโครงการ e-Office ประจำไตรมาส",
            "description": "เอกสารส่งออกถึงคู่ค้าและฝ่ายตรวจสอบภายนอกสรุปความคืบหน้าการพัฒนาระบบ",
            "priority": DocumentPriority.NORMAL.value,
            "status": DocumentStatus.SENT.value,
            "sender_id": manager.id,
            "from_department_id": depts["ENG"].id if "ENG" in depts else None,
            "to_department_id": depts["FIN"].id if "FIN" in depts else None,
            "external_org": "บริษัท พาร์ทเนอร์โซลูชัน จำกัด",
            "recipients": [
                (admin.id, RecipientStatus.READ.value, "ตรวจทานเรียบร้อย", now - timedelta(hours=1)),
            ],
        },
        {
            "doc_number": "INT-2026-0001",
            "doc_type": DocumentType.INTERNAL.value,
            "title": "บันทึกข้อความแจ้งแนวทางการใช้งานระบบยื่นใบลาและจองห้องประชุมออนไลน์",
            "description": "ประกาศภายในให้ทุกแผนกเริ่มใช้งานระบบ e-Office สำหรับการยื่นใบลาและจองห้องประชุม",
            "priority": DocumentPriority.NORMAL.value,
            "status": DocumentStatus.SENT.value,
            "sender_id": admin.id,
            "from_department_id": depts["HR"].id if "HR" in depts else None,
            "to_department_id": depts["ENG"].id if "ENG" in depts else None,
            "external_org": None,
            "recipients": [
                (manager.id, RecipientStatus.ACKNOWLEDGED.value, "แจ้งต่อให้ทีมวิศวกรรมแล้ว", now - timedelta(hours=2)),
                (staff.id, RecipientStatus.PENDING.value, None, None),
            ],
        },
    ]

    created_doc_sample: Document | None = None
    for spec in sample_docs:
        existing_doc = db.execute(
            select(Document).where(Document.doc_number == spec["doc_number"])
        ).scalar_one_or_none()
        _ensure_doc_sequence(db, spec["doc_type"], seq_year, 1)
        if existing_doc is None:
            doc = Document(
                doc_number=spec["doc_number"],
                doc_type=spec["doc_type"],
                title=spec["title"],
                description=spec["description"],
                priority=spec["priority"],
                status=spec["status"],
                sender_id=spec["sender_id"],
                from_department_id=spec["from_department_id"],
                to_department_id=spec["to_department_id"],
                external_org=spec["external_org"],
            )
            db.add(doc)
            db.flush()
            for recipient_uid, rec_status, note, action_at in spec["recipients"]:
                db.add(
                    DocumentRecipient(
                        document_id=doc.id,
                        recipient_user_id=recipient_uid,
                        status=rec_status,
                        note=note,
                        action_at=action_at,
                    )
                )
            counts["documents"] += 1
            if created_doc_sample is None:
                created_doc_sample = doc

    # 2. Sample Leave Requests for staff@eoffice.local (1 APPROVED + 1 PENDING)
    existing_staff_leaves = list(
        db.execute(select(LeaveRequest).where(LeaveRequest.employee_id == staff.id)).scalars()
    )
    created_approved_leave: LeaveRequest | None = None
    if not existing_staff_leaves and "ANNUAL" in leave_types and "PERSONAL" in leave_types:
        today = date.today()
        approved_start = today - timedelta(days=10)
        approved_end = today - timedelta(days=9)
        if approved_start.year != today.year:
            approved_start = date(today.year, 1, 5)
            approved_end = date(today.year, 1, 6)

        approved_leave = LeaveRequest(
            employee_id=staff.id,
            leave_type_id=leave_types["ANNUAL"].id,
            start_date=approved_start,
            end_date=approved_end,
            total_days=Decimal("2.00"),
            reason="ลาพักร้อนประจำปีร่วมงานครอบครัว",
            status=LeaveStatus.APPROVED.value,
            approver_id=manager.id,
            approver_comment="อนุมัติเรียบร้อย ส่งมอบงานให้ทีมเรียบร้อยแล้ว",
            decided_at=now - timedelta(days=12),
        )
        db.add(approved_leave)

        pending_start = today + timedelta(days=5)
        pending_end = today + timedelta(days=5)
        pending_leave = LeaveRequest(
            employee_id=staff.id,
            leave_type_id=leave_types["PERSONAL"].id,
            start_date=pending_start,
            end_date=pending_end,
            total_days=Decimal("1.00"),
            reason="ลากิจติดต่อราชการและต่อใบอนุญาต",
            status=LeaveStatus.PENDING.value,
        )
        db.add(pending_leave)
        db.flush()
        created_approved_leave = approved_leave
        counts["leave_requests"] += 2

    # 3. Sample Meeting Room Bookings for tomorrow (09:00-10:30 & 13:30-15:00 ICT/+07:00)
    existing_bookings = list(db.execute(select(RoomBooking)).scalars())
    if not existing_bookings and "MR-A" in rooms and "MR-B" in rooms:
        bkk_tz = timezone(timedelta(hours=7))
        tomorrow = (now.astimezone(bkk_tz) + timedelta(days=1)).date()

        slot1_start = datetime.combine(tomorrow, time(9, 0), tzinfo=bkk_tz).astimezone(timezone.utc)
        slot1_end = datetime.combine(tomorrow, time(10, 30), tzinfo=bkk_tz).astimezone(timezone.utc)
        slot2_start = datetime.combine(tomorrow, time(13, 30), tzinfo=bkk_tz).astimezone(timezone.utc)
        slot2_end = datetime.combine(tomorrow, time(15, 0), tzinfo=bkk_tz).astimezone(timezone.utc)

        db.add(
            RoomBooking(
                room_id=rooms["MR-A"].id,
                booked_by=manager.id,
                title="ประชุม Sprint Planning ทีมวิศวกรรม",
                description="วางแผนงานประจำสัปดาห์และติดตามความคืบหน้าระบบ e-Office",
                start_time=slot1_start,
                end_time=slot1_end,
                status=BookingStatus.CONFIRMED.value,
            )
        )
        db.add(
            RoomBooking(
                room_id=rooms["MR-B"].id,
                booked_by=admin.id,
                title="สรุปนโยบายความปลอดภัยและสิทธิ์ผู้ใช้งาน",
                description="ทบทวนสิทธิ์ RBAC และรายการ Audit Log ประจำเดือน",
                start_time=slot2_start,
                end_time=slot2_end,
                status=BookingStatus.CONFIRMED.value,
            )
        )
        counts["room_bookings"] += 2

    # 4. Initial Sample Audit Logs (idempotent via SYSTEM_SEEDED marker)
    seeded_marker = db.execute(
        select(AuditLog).where(AuditLog.action == "SYSTEM_SEEDED")
    ).scalar_one_or_none()
    if seeded_marker is None:
        record_audit_log(
            db,
            actor_id=admin.id,
            action="SYSTEM_SEEDED",
            entity_type="system",
            new_values={
                "documents": counts["documents"],
                "leave_requests": counts["leave_requests"],
                "room_bookings": counts["room_bookings"],
            },
            ip_address="127.0.0.1",
            user_agent="eoffice-db-seed",
        )
        counts["audit_logs"] += 1

        if created_doc_sample is not None:
            record_audit_log(
                db,
                actor_id=admin.id,
                action="DOC_CREATED",
                entity_type="document",
                entity_id=created_doc_sample.id,
                new_values={
                    "doc_number": created_doc_sample.doc_number,
                    "title": created_doc_sample.title,
                    "status": created_doc_sample.status,
                },
                ip_address="127.0.0.1",
                user_agent="eoffice-db-seed",
            )
            counts["audit_logs"] += 1

        if created_approved_leave is not None:
            record_audit_log(
                db,
                actor_id=manager.id,
                action="LEAVE_APPROVED",
                entity_type="leave_request",
                entity_id=created_approved_leave.id,
                old_values={"status": LeaveStatus.PENDING.value},
                new_values={
                    "status": LeaveStatus.APPROVED.value,
                    "approver_comment": created_approved_leave.approver_comment,
                },
                ip_address="127.0.0.1",
                user_agent="eoffice-db-seed",
            )
            counts["audit_logs"] += 1

    db.commit()
    return counts


def run_seed(retries: int = 10, delay_seconds: float = 2.0, create_tables: bool = False) -> None:
    for attempt in range(1, retries + 1):
        try:
            if create_tables:
                Base.metadata.create_all(bind=engine)
            with SessionLocal() as db:
                base_counts = seed_database(db)
                demo_counts = seed_demo_records(db)
            logger.info("Database seed completed: base=%s demo=%s", base_counts, demo_counts)
            print(f"Database seed completed: base={base_counts} demo={demo_counts}")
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
            time_module.sleep(delay_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_seed()
