from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db_seed import seed_demo_records
from tests.conftest import auth_headers


def test_users_directory_accessible_by_staff_without_sensitive_fields(
    client: TestClient,
    staff_tokens: dict,
) -> None:
    sh = auth_headers(staff_tokens["access_token"])
    res = client.get("/api/v1/users/directory", headers=sh)
    assert res.status_code == 200
    items = res.json()
    assert len(items) >= 3
    for u in items:
        assert {"id", "full_name", "email", "role"}.issubset(u.keys())
        assert "password_hash" not in u
        assert "password" not in u


def test_dashboard_summary_per_role(
    client: TestClient,
    admin_tokens: dict,
    manager_tokens: dict,
    staff_tokens: dict,
) -> None:
    admin_sum = client.get(
        "/api/v1/dashboard/summary",
        headers=auth_headers(admin_tokens["access_token"]),
    )
    assert admin_sum.status_code == 200
    a = admin_sum.json()
    assert a["departments_count"] == 6
    assert a["users_count"] == 4
    assert a["active_rooms_count"] == 3
    assert isinstance(a["audit_logs_count"], int)
    assert isinstance(a["pending_endorsements_count"], int)

    mgr_sum = client.get(
        "/api/v1/dashboard/summary",
        headers=auth_headers(manager_tokens["access_token"]),
    )
    assert mgr_sum.status_code == 200
    assert mgr_sum.json()["audit_logs_count"] is None
    assert mgr_sum.json()["users_count"] == 3

    staff_sum = client.get(
        "/api/v1/dashboard/summary",
        headers=auth_headers(staff_tokens["access_token"]),
    )
    assert staff_sum.status_code == 200
    assert staff_sum.json()["audit_logs_count"] is None


def test_seed_demo_records_is_idempotent(seeded_db: Session) -> None:
    first = seed_demo_records(seeded_db)
    assert first == {
        "documents": 3,
        "leave_requests": 3,
        "room_bookings": 2,
        "audit_logs": 4,
    }

    second = seed_demo_records(seeded_db)
    assert second == {
        "documents": 0,
        "leave_requests": 0,
        "room_bookings": 0,
        "audit_logs": 0,
    }
