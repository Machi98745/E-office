from __future__ import annotations

from pathlib import Path
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.db_seed import seed_database
from app.models.booking import MeetingRoom
from app.models.department import Department
from app.models.leave import LeaveType
from app.models.user import User

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MIGRATION_001_SQL = PROJECT_ROOT / "supabase" / "migrations" / "001_initial_schema.sql"
MIGRATION_002_SQL = PROJECT_ROOT / "supabase" / "migrations" / "002_university_eoffice.sql"
SEED_SQL = PROJECT_ROOT / "supabase" / "seed.sql"

EXPECTED_TABLES = {
    "departments",
    "users",
    "refresh_tokens",
    "document_sequences",
    "documents",
    "document_recipients",
    "document_endorsements",
    "leave_types",
    "leave_requests",
    "meeting_rooms",
    "room_bookings",
    "audit_logs",
}


def test_orm_metadata_defines_all_12_tables() -> None:
    defined = set(Base.metadata.tables.keys())
    assert EXPECTED_TABLES == defined
    assert len(defined) == 12


def test_seed_database_is_idempotent(db_session: Session) -> None:
    first = seed_database(db_session)
    assert first == {
        "departments": 6,
        "leave_types": 4,
        "meeting_rooms": 3,
        "users": 4,
    }

    second = seed_database(db_session)
    assert second == {
        "departments": 0,
        "leave_types": 0,
        "meeting_rooms": 0,
        "users": 0,
    }

    assert db_session.execute(select(func.count(Department.id))).scalar_one() == 6
    assert db_session.execute(select(func.count(LeaveType.id))).scalar_one() == 4
    assert db_session.execute(select(func.count(MeetingRoom.id))).scalar_one() == 3
    assert db_session.execute(select(func.count(User.id))).scalar_one() == 4


def test_sql_migrations_contain_all_12_tables_and_university_constraints() -> None:
    assert MIGRATION_001_SQL.exists(), f"Missing {MIGRATION_001_SQL}"
    assert MIGRATION_002_SQL.exists(), f"Missing {MIGRATION_002_SQL}"
    sql1 = MIGRATION_001_SQL.read_text(encoding="utf-8")
    sql2 = MIGRATION_002_SQL.read_text(encoding="utf-8")

    # Extensions
    assert "CREATE EXTENSION IF NOT EXISTS pgcrypto" in sql1
    assert "CREATE EXTENSION IF NOT EXISTS btree_gist" in sql1

    # All 12 tables created idempotently
    created_tables = set(
        re.findall(r"CREATE TABLE IF NOT EXISTS\s+([a-z_]+)\s*\(", sql1, flags=re.IGNORECASE)
    )
    assert created_tables == EXPECTED_TABLES

    # Key constraints & atomic BE function
    assert "CHECK (end_date >= start_date)" in sql1
    assert "CHECK (total_days > 0)" in sql1
    assert "EXCLUDE USING gist" in sql1
    assert "tstzrange(start_time, end_time, '[)') WITH &&" in sql1
    assert "WHERE (status = 'CONFIRMED')" in sql1
    assert "CREATE OR REPLACE FUNCTION next_document_number" in sql1
    assert "ON CONFLICT (doc_type, year)" in sql1
    assert "CREATE OR REPLACE FUNCTION set_updated_at()" in sql1

    # University upgrade migration 002 checks
    assert "ADD COLUMN IF NOT EXISTS job_title" in sql2
    assert "ADD COLUMN IF NOT EXISTS official_book_no" in sql2
    assert "ADD COLUMN IF NOT EXISTS confidentiality" in sql2
    assert "'VERY_URGENT'" in sql2
    assert "CREATE TABLE IF NOT EXISTS document_endorsements" in sql2
    assert "p_year + 543" in sql2


def test_sql_seed_is_idempotent_with_university_data() -> None:
    assert SEED_SQL.exists(), f"Missing {SEED_SQL}"
    sql = SEED_SQL.read_text(encoding="utf-8")

    insert_count = len(re.findall(r"\bINSERT INTO\b", sql, flags=re.IGNORECASE))
    conflict_count = len(re.findall(r"ON CONFLICT\s*\([^)]+\)\s*DO NOTHING", sql, flags=re.IGNORECASE))
    assert insert_count == 3
    assert conflict_count == insert_count
    for code in (
        "'PRES'",
        "'FENG'",
        "'FSCI'",
        "'REG'",
        "'FIN'",
        "'OIT'",
        "'SICK'",
        "'PERSONAL'",
        "'ANNUAL'",
        "'OFFICIAL'",
        "'ENG-301'",
        "'SCI-202'",
        "'PRES-501'",
    ):
        assert code in sql
