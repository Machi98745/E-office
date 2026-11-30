"""Idempotent database seed script for Thai University e-Office (UniOffice).

Seeds faculties/offices, university leave types, meeting rooms, 4 demo accounts
(Admin, Department Chair, Dean, Lecturer), valid sample PDF files, and demo records
across all modules.

Run with:
    python -m app.db_seed
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import logging
from pathlib import Path
import time as time_module

from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password, utc_now
from app.models.audit_log import AuditLog
from app.models.booking import BookingStatus, MeetingRoom, RoomBooking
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
from app.models.leave import LeaveRequest, LeaveStatus, LeaveType
from app.models.user import User, UserRole
from app.services.audit_service import record_audit_log

logger = logging.getLogger(__name__)

DEFAULT_DEPARTMENTS = [
    ("PRES", "สำนักงานอธิการบดี"),
    ("FENG", "คณะวิศวกรรมศาสตร์"),
    ("FSCI", "คณะวิทยาศาสตร์และเทคโนโลยี"),
    ("REG", "กองทะเบียนและประมวลผล"),
    ("FIN", "กองคลังและพัสดุ"),
    ("OIT", "สำนักวิทยบริการและเทคโนโลยีสารสนเทศ"),
]

DEFAULT_LEAVE_TYPES = [
    ("SICK", "ลาป่วย", 60, True),
    ("PERSONAL", "ลากิจส่วนตัว", 45, False),
    ("ANNUAL", "ลาพักผ่อน", 10, False),
    ("OFFICIAL", "ลาไปราชการ / อบรมสัมมนา", 30, True),
]

DEFAULT_MEETING_ROOMS = [
    (
        "ENG-301",
        "ห้องประชุมคณะวิศวกรรมศาสตร์ ชั้น 3",
        "อาคารวิศวกรรม 1 ชั้น 3",
        20,
        ["โปรเจคเตอร์ 4K", "ระบบประชุมทางไกล", "ไวท์บอร์ด"],
    ),
    (
        "SCI-202",
        "ห้องสัมมนา อาคารวิทยาศาสตร์",
        "อาคารวิทยาศาสตร์และเทคโนโลยี ชั้น 2",
        40,
        ["จอแสดงผลคู่", "เครื่องเสียงและไมโครโฟน", "ระบบบันทึกวิดีโอ"],
    ),
    (
        "PRES-501",
        "ห้องประชุมสภามหาวิทยาลัย",
        "อาคารสำนักงานอธิการบดี ชั้น 5",
        30,
        ["ระบบประชุมทางไกล", "ไมโครโฟนประจำที่นั่ง", "จอ LED ขนาดใหญ่"],
    ),
]

SAMPLE_PDF_INCOMING = "11111111-1111-4111-8111-111111111101.pdf"
SAMPLE_PDF_MEMO = "11111111-1111-4111-8111-111111111102.pdf"
SAMPLE_PDF_MEDICAL = "11111111-1111-4111-8111-111111111103.pdf"


def _build_valid_pdf_bytes(title: str, subtitle: str, lines: list[str]) -> bytes:
    """Build a minimal, standards-compliant PDF 1.4 document with valid xref offsets."""

    def _esc(text_val: str) -> str:
        safe = "".join(ch if 32 <= ord(ch) <= 126 else " " for ch in text_val)
        return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    stream_cmds = [
        "BT",
        "/F1 18 Tf",
        "50 760 Td",
        f"({_esc(title)}) Tj",
        "/F1 12 Tf",
        "0 -26 Td",
        f"({_esc(subtitle)}) Tj",
        "0 -18 Td",
        "(------------------------------------------------------------------) Tj",
    ]
    for line in lines:
        stream_cmds.append("0 -20 Td")
        stream_cmds.append(f"({_esc(line)}) Tj")
    stream_cmds.append("ET")
    stream_bytes = ("\n".join(stream_cmds) + "\n").encode("ascii")

    objects: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"endstream\nendobj\n"
        ),
    ]

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    out.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(out)


def ensure_sample_pdfs() -> None:
    """Create deterministic, valid sample PDF files in UPLOAD_DIR if missing."""
    root = Path(settings.UPLOAD_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)

    samples = [
        (
            SAMPLE_PDF_INCOMING,
            "UniOffice - Incoming Official Letter",
            "Ref: MHESI 0201.3/1245 | Reg No: IN-2569-0001",
            [
                "From: Ministry of Higher Education, Science, Research and Innovation",
                "To: Faculty of Engineering, University",
                "Subject: Invitation to National Smart University Cloud Summit 2569",
                "Priority: Very Urgent | Confidentiality: Normal",
                "This is a sample PDF generated by UniOffice e-Office System.",
            ],
        ),
        (
            SAMPLE_PDF_MEMO,
            "UniOffice - Internal Memorandum",
            "Ref: MHESI 6601.02/0001 | Reg No: INT-2569-0001",
            [
                "From: Department of Computer Engineering, Faculty of Engineering",
                "To: Dean of Faculty of Engineering (via Department Chair)",
                "Subject: Request for Approval of AI Lab Server Equipment Budget",
                "Endorsement Step 1: Asst. Prof. Dr. Somchai Jaidee (Endorsed)",
                "Endorsement Step 2: Assoc. Prof. Dr. Wipada Sukcharoen (Pending)",
            ],
        ),
        (
            SAMPLE_PDF_MEDICAL,
            "UniOffice - Medical Certificate Attachment",
            "Employee: Kittipong Rattanachot | Faculty of Engineering",
            [
                "Document Type: Medical Certificate (Sample for Sick Leave)",
                "Issued by: University Medical Center",
                "Recommendation: Rest for 2 calendar days",
                "Status: Verified and Attached to Leave Request",
            ],
        ),
    ]

    for filename, title, subtitle, lines in samples:
        target = root / filename
        if not target.exists():
            target.write_bytes(_build_valid_pdf_bytes(title, subtitle, lines))


def seed_database(db: Session) -> dict[str, int]:
    """Seed university reference data and 4 demo accounts idempotently."""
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

    # 1. Admin (สำนักวิทยบริการและเทคโนโลยีสารสนเทศ)
    admin = db.execute(
        select(User).where(User.email == "admin@eoffice.local")
    ).scalar_one_or_none()
    if admin is None:
        admin = User(
            email="admin@eoffice.local",
            password_hash=hash_password("Admin1234!"),
            full_name="นายธนากร วัฒนากูล",
            job_title="ผู้ดูแลระบบสารสนเทศ",
            role=UserRole.ADMIN.value,
            department_id=departments_by_code["OIT"].id,
            is_active=True,
        )
        db.add(admin)
        db.flush()
        created_counts["users"] += 1

    # 2. Dean (คณบดีคณะวิศวกรรมศาสตร์)
    dean = db.execute(
        select(User).where(User.email == "dean@eoffice.local")
    ).scalar_one_or_none()
    if dean is None:
        dean = User(
            email="dean@eoffice.local",
            password_hash=hash_password("Dean1234!"),
            full_name="รศ.ดร.วิภาดา สุขเจริญ",
            job_title="คณบดีคณะวิศวกรรมศาสตร์",
            role=UserRole.MANAGER.value,
            department_id=departments_by_code["FENG"].id,
            is_active=True,
        )
        db.add(dean)
        db.flush()
        created_counts["users"] += 1

    # 3. Department Chair (หัวหน้าภาควิชาวิศวกรรมคอมพิวเตอร์)
    manager = db.execute(
        select(User).where(User.email == "manager@eoffice.local")
    ).scalar_one_or_none()
    if manager is None:
        manager = User(
            email="manager@eoffice.local",
            password_hash=hash_password("Manager1234!"),
            full_name="ผศ.ดร.สมชาย ใจดี",
            job_title="หัวหน้าภาควิชาวิศวกรรมคอมพิวเตอร์",
            role=UserRole.MANAGER.value,
            department_id=departments_by_code["FENG"].id,
            manager_id=dean.id,
            is_active=True,
        )
        db.add(manager)
        db.flush()
        created_counts["users"] += 1

    # 4. Lecturer / Staff (อาจารย์ประจำภาควิชาวิศวกรรมคอมพิวเตอร์)
    staff = db.execute(
        select(User).where(User.email == "staff@eoffice.local")
    ).scalar_one_or_none()
    if staff is None:
        staff = User(
            email="staff@eoffice.local",
            password_hash=hash_password("Staff1234!"),
            full_name="อ.กิตติพงษ์ รัตนโชติ",
            job_title="อาจารย์ประจำภาควิชาวิศวกรรมคอมพิวเตอร์",
            role=UserRole.STAFF.value,
            department_id=departments_by_code["FENG"].id,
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
    """Seed idempotent university demo documents, endorsements, leaves, bookings, and sample PDFs."""
    ensure_sample_pdfs()

    counts = {
        "documents": 0,
        "leave_requests": 0,
        "room_bookings": 0,
        "audit_logs": 0,
    }

    admin = db.execute(select(User).where(User.email == "admin@eoffice.local")).scalar_one_or_none()
    manager = db.execute(select(User).where(User.email == "manager@eoffice.local")).scalar_one_or_none()
    dean = db.execute(select(User).where(User.email == "dean@eoffice.local")).scalar_one_or_none()
    staff = db.execute(select(User).where(User.email == "staff@eoffice.local")).scalar_one_or_none()
    if admin is None or manager is None or dean is None or staff is None:
        return counts

    depts = {d.code: d for d in db.execute(select(Department)).scalars()}
    leave_types = {lt.code: lt for lt in db.execute(select(LeaveType)).scalars()}
    rooms = {r.code: r for r in db.execute(select(MeetingRoom)).scalars()}

    now = utc_now()
    be_year = now.year + 543 if now.year < 2400 else now.year
    # Keep deterministic year 2569 if system clock is 2026
    seq_year = be_year

    # 1. Sample University Documents with Thai B.E. registration & MHESI (อว) book numbers
    sample_docs = [
        {
            "doc_number": f"รับ-{seq_year}-0001",
            "official_book_no": "อว 0201.3/1245",
            "doc_type": DocumentType.INCOMING.value,
            "title": "ขอเชิญร่วมประชุมเชิงปฏิบัติการโครงการมหาวิทยาลัยดิจิทัล (Smart University)",
            "description": "หนังสือเชิญจากสำนักงานปลัดกระทรวง อว. เพื่อส่งผู้แทนคณะวิศวกรรมศาสตร์เข้าร่วมประชุมแลกเปลี่ยนแนวทางการพัฒนาสารบรรณอิเล็กทรอนิกส์",
            "priority": DocumentPriority.VERY_URGENT.value,
            "confidentiality": DocumentConfidentiality.NORMAL.value,
            "status": DocumentStatus.RECEIVED.value,
            "file_url": f"{settings.API_V1_PREFIX}/files/{SAMPLE_PDF_INCOMING}",
            "sender_id": admin.id,
            "from_department_id": depts["PRES"].id if "PRES" in depts else None,
            "to_department_id": depts["FENG"].id if "FENG" in depts else None,
            "external_org": "กระทรวงการอุดมศึกษา วิทยาศาสตร์ วิจัยและนวัตกรรม (อว.)",
            "recipients": [
                (manager.id, RecipientStatus.ACKNOWLEDGED.value, "รับทราบและมอบหมายอาจารย์ผู้แทนเรียบร้อย", now - timedelta(hours=3)),
                (staff.id, RecipientStatus.PENDING.value, None, None),
            ],
            "endorsements": [],
        },
        {
            "doc_number": f"ภายใน-{seq_year}-0001",
            "official_book_no": "อว 6601.02/0001",
            "doc_type": DocumentType.INTERNAL.value,
            "title": "ขออนุมัติงบประมาณจัดซื้อเครื่องแม่ข่ายประมวลผลสำหรับห้องปฏิบัติการ AI",
            "description": "บันทึกข้อความเสนอผ่านหัวหน้าภาควิชาวิศวกรรมคอมพิวเตอร์ เพื่อเสนอคณบดีคณะวิศวกรรมศาสตร์พิจารณาลงนามอนุมัติ",
            "priority": DocumentPriority.URGENT.value,
            "confidentiality": DocumentConfidentiality.NORMAL.value,
            "status": DocumentStatus.PENDING_APPROVAL.value,
            "file_url": f"{settings.API_V1_PREFIX}/files/{SAMPLE_PDF_MEMO}",
            "sender_id": staff.id,
            "from_department_id": depts["FENG"].id if "FENG" in depts else None,
            "to_department_id": depts["FIN"].id if "FIN" in depts else None,
            "external_org": None,
            "recipients": [
                (manager.id, RecipientStatus.READ.value, "ตรวจสอบรายการครุภัณฑ์เบื้องต้นแล้ว", now - timedelta(hours=2)),
                (dean.id, RecipientStatus.PENDING.value, None, None),
            ],
            "endorsements": [
                (
                    1,
                    manager.id,
                    manager.job_title,
                    EndorsementAction.ENDORSED.value,
                    "เห็นควรอนุมัติตามเสนอ เพื่อรองรับการเรียนการสอนและงานวิจัยภาควิชา เสนอคณบดีเพื่อโปรดพิจารณาลงนาม",
                    now - timedelta(hours=2),
                ),
                (
                    2,
                    dean.id,
                    dean.job_title,
                    EndorsementAction.PENDING.value,
                    None,
                    None,
                ),
            ],
        },
        {
            "doc_number": f"ส่ง-{seq_year}-0001",
            "official_book_no": "อว 6601.01/0001",
            "doc_type": DocumentType.OUTGOING.value,
            "title": "ส่งรายงานผลการประกันคุณภาพการศึกษาภายใน (IQA) ประจำปีการศึกษา 2568",
            "description": "หนังสือส่งออกจากคณะวิศวกรรมศาสตร์และสำนักงานอธิการบดี เพื่อรายงานผลการประเมินคุณภาพหลักสูตรต่อหน่วยงานภายนอก",
            "priority": DocumentPriority.NORMAL.value,
            "confidentiality": DocumentConfidentiality.CONFIDENTIAL.value,
            "status": DocumentStatus.SENT.value,
            "file_url": None,
            "sender_id": dean.id,
            "from_department_id": depts["FENG"].id if "FENG" in depts else None,
            "to_department_id": depts["PRES"].id if "PRES" in depts else None,
            "external_org": "สำนักงานรับรองมาตรฐานและประเมินคุณภาพการศึกษา (สมศ.)",
            "recipients": [
                (admin.id, RecipientStatus.ACKNOWLEDGED.value, "จัดเก็บเข้าสารบรรณกลางเรียบร้อย", now - timedelta(hours=1)),
            ],
            "endorsements": [],
        },
    ]

    created_memo_doc: Document | None = None
    for spec in sample_docs:
        existing_doc = db.execute(
            select(Document).where(Document.doc_number == spec["doc_number"])
        ).scalar_one_or_none()
        _ensure_doc_sequence(db, spec["doc_type"], seq_year, 1)
        if existing_doc is None:
            doc = Document(
                doc_number=spec["doc_number"],
                official_book_no=spec["official_book_no"],
                doc_type=spec["doc_type"],
                title=spec["title"],
                description=spec["description"],
                priority=spec["priority"],
                confidentiality=spec["confidentiality"],
                status=spec["status"],
                file_url=spec["file_url"],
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
            for step_order, signer_uid, signer_title, act, comment, acted_at in spec["endorsements"]:
                db.add(
                    DocumentEndorsement(
                        document_id=doc.id,
                        step_order=step_order,
                        signer_id=signer_uid,
                        signer_title=signer_title,
                        action=act,
                        comment=comment,
                        acted_at=acted_at,
                    )
                )
            counts["documents"] += 1
            if spec["doc_type"] == DocumentType.INTERNAL.value:
                created_memo_doc = doc

    # 2. Sample University Leave Requests for staff (1 APPROVED SICK w/ PDF + 1 PENDING ANNUAL + 1 PENDING OFFICIAL)
    existing_staff_leaves = list(
        db.execute(select(LeaveRequest).where(LeaveRequest.employee_id == staff.id)).scalars()
    )
    created_approved_leave: LeaveRequest | None = None
    if (
        not existing_staff_leaves
        and "SICK" in leave_types
        and "ANNUAL" in leave_types
        and "OFFICIAL" in leave_types
    ):
        today = date.today()
        approved_start = today - timedelta(days=10)
        approved_end = today - timedelta(days=9)
        if approved_start.year != today.year:
            approved_start = date(today.year, 1, 5)
            approved_end = date(today.year, 1, 6)

        approved_leave = LeaveRequest(
            employee_id=staff.id,
            leave_type_id=leave_types["SICK"].id,
            start_date=approved_start,
            end_date=approved_end,
            total_days=Decimal("2.00"),
            reason="ลาป่วยมีไข้สูง แพทย์แนะนำให้พักรักษาตัว 2 วัน (แนบใบรับรองแพทย์แล้ว)",
            attachment_url=f"{settings.API_V1_PREFIX}/files/{SAMPLE_PDF_MEDICAL}",
            status=LeaveStatus.APPROVED.value,
            approver_id=manager.id,
            approver_comment="อนุมัติเรียบร้อย ขอให้หายป่วยไวๆ และประสานอาจารย์สอนแทนแล้ว",
            decided_at=now - timedelta(days=11),
        )
        db.add(approved_leave)

        pending_annual = LeaveRequest(
            employee_id=staff.id,
            leave_type_id=leave_types["ANNUAL"].id,
            start_date=today + timedelta(days=6),
            end_date=today + timedelta(days=7),
            total_days=Decimal("2.00"),
            reason="ขอลาพักผ่อนประจำปีช่วงหลังสอบกลางภาค (ไม่มีคาบสอนในช่วงเวลาดังกล่าว)",
            status=LeaveStatus.PENDING.value,
        )
        db.add(pending_annual)

        pending_official = LeaveRequest(
            employee_id=staff.id,
            leave_type_id=leave_types["OFFICIAL"].id,
            start_date=today + timedelta(days=12),
            end_date=today + timedelta(days=13),
            total_days=Decimal("2.00"),
            reason="ลาไปราชการนำเสนอบทความวิจัยระดับชาติทางวิศวกรรมคอมพิวเตอร์ (NCCIT)",
            attachment_url=f"{settings.API_V1_PREFIX}/files/{SAMPLE_PDF_INCOMING}",
            status=LeaveStatus.PENDING.value,
        )
        db.add(pending_official)

        db.flush()
        created_approved_leave = approved_leave
        counts["leave_requests"] += 3

    # 3. Sample University Meeting Room Bookings for tomorrow
    existing_bookings = list(db.execute(select(RoomBooking)).scalars())
    if not existing_bookings and "ENG-301" in rooms and "PRES-501" in rooms:
        bkk_tz = timezone(timedelta(hours=7))
        tomorrow = (now.astimezone(bkk_tz) + timedelta(days=1)).date()

        slot1_start = datetime.combine(tomorrow, time(9, 0), tzinfo=bkk_tz).astimezone(timezone.utc)
        slot1_end = datetime.combine(tomorrow, time(11, 0), tzinfo=bkk_tz).astimezone(timezone.utc)
        slot2_start = datetime.combine(tomorrow, time(13, 30), tzinfo=bkk_tz).astimezone(timezone.utc)
        slot2_end = datetime.combine(tomorrow, time(15, 30), tzinfo=bkk_tz).astimezone(timezone.utc)

        db.add(
            RoomBooking(
                room_id=rooms["ENG-301"].id,
                booked_by=manager.id,
                title="ประชุมคณะกรรมการบริหารหลักสูตรวิศวกรรมคอมพิวเตอร์",
                description="พิจารณารายวิชาเลือกใหม่และแผนการรับนักศึกษาประจำปีการศึกษา 2569",
                start_time=slot1_start,
                end_time=slot1_end,
                status=BookingStatus.CONFIRMED.value,
            )
        )
        db.add(
            RoomBooking(
                room_id=rooms["PRES-501"].id,
                booked_by=dean.id,
                title="ประชุมคณะกรรมการประจำคณะและผู้บริหารมหาวิทยาลัย",
                description="ติดตามแผนยุทธศาสตร์มหาวิทยาลัยดิจิทัลและงบประมาณวิจัย",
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
                "profile": "thai_university_eoffice",
                "documents": counts["documents"],
                "leave_requests": counts["leave_requests"],
                "room_bookings": counts["room_bookings"],
            },
            ip_address="127.0.0.1",
            user_agent="unioffice-db-seed",
        )
        counts["audit_logs"] += 1

        if created_memo_doc is not None:
            record_audit_log(
                db,
                actor_id=staff.id,
                action="DOC_CREATED",
                entity_type="document",
                entity_id=created_memo_doc.id,
                new_values={
                    "doc_number": created_memo_doc.doc_number,
                    "official_book_no": created_memo_doc.official_book_no,
                    "title": created_memo_doc.title,
                    "status": created_memo_doc.status,
                },
                ip_address="127.0.0.1",
                user_agent="unioffice-db-seed",
            )
            counts["audit_logs"] += 1

            record_audit_log(
                db,
                actor_id=manager.id,
                action="DOC_ENDORSED",
                entity_type="document",
                entity_id=created_memo_doc.id,
                old_values={"step_order": 1, "step_action": "PENDING"},
                new_values={
                    "doc_number": created_memo_doc.doc_number,
                    "step_order": 1,
                    "step_action": "ENDORSED",
                    "comment": "เห็นควรอนุมัติตามเสนอ เสนอคณบดีเพื่อโปรดพิจารณาลงนาม",
                },
                ip_address="127.0.0.1",
                user_agent="unioffice-db-seed",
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
                user_agent="unioffice-db-seed",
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
