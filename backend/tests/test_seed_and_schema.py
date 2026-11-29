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
MIGRATION_SQL = PROJECT_ROOT / "supabase" / "migrations" / "001_initial_schema.sql"
SEED_SQL = PROJECT_ROOT / "supabase" / "seed.sql"

EXPECTED_TABLES = {
    "departments",
    "users",
    "refresh_tokens",
    "document_sequences",
    "documents",
    "document_recipients",
    "leave_types",
    "leave_requests",
    "meeting_rooms",
    "room_bookings",
    "audit_logs",
}


def test_orm_metadata_defines_all_11_tables() -> None:
    defined = set(Base.metadata.tables.keys())
    assert EXPECTED_TABLES.issubset(defined)
    assert len(defined) == 11


def test_seed_database_is_idempotent(db_session: Session) -> None:
    first = seed_database(db_session)
    assert first == {
        "departments": 4,
        "leave_types": 3,
        "meeting_rooms": 3,
        "users": 3,
    }

    second = seed_database(db_session)
    assert second == {
        "departments": 0,
        "leave_types": 0,
        "meeting_rooms": 0,
        "users": 0,
    }

    assert db_session.execute(select(func.count(Department.id))).scalar_one() == 4
    assert db_session.execute(select(func.count(LeaveType.id))).scalar_one() == 3
    assert db_session.execute(select(func.count(MeetingRoom.id))).scalar_one() == 3
    assert db_session.execute(select(func.count(User.id))).scalar_one() == 3


def test_sql_migration_contains_all_11_tables_and_key_constraints() -> None:
    assert MIGRATION_SQL.exists(), f"Missing {MIGRATION_SQL}"
    sql = MIGRATION_SQL.read_text(encoding="utf-8")

    # Extensions
    assert "CREATE EXTENSION IF NOT EXISTS pgcrypto" in sql
    assert "CREATE EXTENSION IF NOT EXISTS btree_gist" in sql

    # All 11 tables created idempotently
    created_tables = set(
        re.findall(r"CREATE TABLE IF NOT EXISTS\s+([a-z_]+)\s*\(", sql, flags=re.IGNORECASE)
    )
    assert created_tables == EXPECTED_TABLES

    # Key constraints & atomic function
    assert "CHECK (end_date >= start_date)" in sql
    assert "CHECK (total_days > 0)" in sql
    assert "EXCLUDE USING gist" in sql
    assert "tstzrange(start_time, end_time, '[)') WITH &&" in sql
    assert "WHERE (status = 'CONFIRMED')" in sql
    assert "CREATE OR REPLACE FUNCTION next_document_number" in sql
    assert "ON CONFLICT (doc_type, year)" in sql
    assert "CREATE OR REPLACE FUNCTION set_updated_at()" in sql


def test_sql_seed_is_idempotent() -> None:
    assert SEED_SQL.exists(), f"Missing {SEED_SQL}"
    sql = SEED_SQL.read_text(encoding="utf-8")

    # All inserts must use ON CONFLICT ... DO NOTHING
    insert_count = len(re.findall(r"\bINSERT INTO\b", sql, flags=re.IGNORECASE))
    conflict_count = len(re.findall(r"ON CONFLICT\s*\([^)]+\)\s*DO NOTHING", sql, flags=re.IGNORECASE))
    assert insert_count == 3
    assert conflict_count == insert_count
    for code in ("'IT'", "'ENG'", "'HR'", "'FIN'", "'ANNUAL'", "'SICK'", "'PERSONAL'", "'MR-A'"):
        assert code in sql
