from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.department import Department
from app.models.user import User
from tests.conftest import auth_headers


def test_list_users_rbac_matrix(
    client: TestClient,
    admin_tokens: dict,
    manager_tokens: dict,
    staff_tokens: dict,
    seeded_db: Session,
) -> None:
    # Add a user in FSCI faculty (outside FENG manager's scope)
    fsci_dept = seeded_db.execute(select(Department).where(Department.code == "FSCI")).scalar_one()
    fsci_create = client.post(
        "/api/v1/users",
        headers=auth_headers(admin_tokens["access_token"]),
        json={
            "email": "fsci.staff@eoffice.local",
            "password": "Password123!",
            "full_name": "FSCI Lecturer",
            "role": "STAFF",
            "department_id": str(fsci_dept.id),
        },
    )
    assert fsci_create.status_code == 201
    fsci_user_id = fsci_create.json()["id"]

    # ADMIN sees all users (including dean + new FSCI lecturer)
    admin_res = client.get("/api/v1/users", headers=auth_headers(admin_tokens["access_token"]))
    assert admin_res.status_code == 200
    admin_emails = {u["email"] for u in admin_res.json()}
    assert {
        "admin@eoffice.local",
        "manager@eoffice.local",
        "dean@eoffice.local",
        "staff@eoffice.local",
        "fsci.staff@eoffice.local",
    }.issubset(admin_emails)

    # MANAGER sees only own faculty/team (FENG: manager, dean, staff — NOT admin in OIT or fsci.staff)
    mgr_res = client.get("/api/v1/users", headers=auth_headers(manager_tokens["access_token"]))
    assert mgr_res.status_code == 200
    mgr_emails = {u["email"] for u in mgr_res.json()}
    assert "manager@eoffice.local" in mgr_emails
    assert "dean@eoffice.local" in mgr_emails
    assert "staff@eoffice.local" in mgr_emails
    assert "admin@eoffice.local" not in mgr_emails
    assert "fsci.staff@eoffice.local" not in mgr_emails

    # Manager cannot view FSCI user directly by ID
    mgr_view_fsci = client.get(
        f"/api/v1/users/{fsci_user_id}",
        headers=auth_headers(manager_tokens["access_token"]),
    )
    assert mgr_view_fsci.status_code == 403

    # STAFF gets 403 on list users
    staff_res = client.get("/api/v1/users", headers=auth_headers(staff_tokens["access_token"]))
    assert staff_res.status_code == 403


def test_get_user_by_id_self_manager_admin_and_errors(
    client: TestClient,
    admin_tokens: dict,
    manager_tokens: dict,
    staff_tokens: dict,
) -> None:
    staff_id = staff_tokens["user"]["id"]
    admin_id = admin_tokens["user"]["id"]

    # Staff can view self
    self_res = client.get(
        f"/api/v1/users/{staff_id}",
        headers=auth_headers(staff_tokens["access_token"]),
    )
    assert self_res.status_code == 200
    assert self_res.json()["id"] == staff_id
    assert "password_hash" not in self_res.json()

    # Staff cannot view other user
    other_res = client.get(
        f"/api/v1/users/{admin_id}",
        headers=auth_headers(staff_tokens["access_token"]),
    )
    assert other_res.status_code == 403

    # Manager can view subordinate in ENG
    mgr_view_staff = client.get(
        f"/api/v1/users/{staff_id}",
        headers=auth_headers(manager_tokens["access_token"]),
    )
    assert mgr_view_staff.status_code == 200

    # Invalid UUID -> 422
    bad_uuid = client.get(
        "/api/v1/users/not-a-valid-uuid",
        headers=auth_headers(admin_tokens["access_token"]),
    )
    assert bad_uuid.status_code == 422

    # Non-existent UUID -> 404
    missing = client.get(
        f"/api/v1/users/{uuid.uuid4()}",
        headers=auth_headers(admin_tokens["access_token"]),
    )
    assert missing.status_code == 404


def test_create_user_admin_only(
    client: TestClient,
    admin_tokens: dict,
    manager_tokens: dict,
    staff_tokens: dict,
) -> None:
    payload = {
        "email": "created.mgr@eoffice.local",
        "password": "Password123!",
        "full_name": "Created Manager",
        "role": "MANAGER",
    }

    assert (
        client.post(
            "/api/v1/users",
            headers=auth_headers(staff_tokens["access_token"]),
            json=payload,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/users",
            headers=auth_headers(manager_tokens["access_token"]),
            json=payload,
        ).status_code
        == 403
    )

    ok = client.post(
        "/api/v1/users",
        headers=auth_headers(admin_tokens["access_token"]),
        json=payload,
    )
    assert ok.status_code == 201
    assert ok.json()["role"] == "MANAGER"
    assert "password_hash" not in ok.json()

    # Duplicate email returns 409
    dup = client.post(
        "/api/v1/users",
        headers=auth_headers(admin_tokens["access_token"]),
        json=payload,
    )
    assert dup.status_code == 409


def test_patch_user_admin_only_and_self_guard(
    client: TestClient,
    admin_tokens: dict,
    manager_tokens: dict,
    staff_tokens: dict,
) -> None:
    admin_id = admin_tokens["user"]["id"]
    staff_id = staff_tokens["user"]["id"]

    # Non-admin cannot patch
    assert (
        client.patch(
            f"/api/v1/users/{staff_id}",
            headers=auth_headers(manager_tokens["access_token"]),
            json={"full_name": "Hacked"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/users/{staff_id}",
            headers=auth_headers(staff_tokens["access_token"]),
            json={"role": "ADMIN"},
        ).status_code
        == 403
    )

    # Admin cannot demote self -> 400
    demote_self = client.patch(
        f"/api/v1/users/{admin_id}",
        headers=auth_headers(admin_tokens["access_token"]),
        json={"role": "STAFF"},
    )
    assert demote_self.status_code == 400

    # Admin cannot deactivate self -> 400
    deactivate_self = client.patch(
        f"/api/v1/users/{admin_id}",
        headers=auth_headers(admin_tokens["access_token"]),
        json={"is_active": False},
    )
    assert deactivate_self.status_code == 400

    # Admin can update another user
    promote = client.patch(
        f"/api/v1/users/{staff_id}",
        headers=auth_headers(admin_tokens["access_token"]),
        json={"full_name": "Senior Staff", "role": "MANAGER"},
    )
    assert promote.status_code == 200
    assert promote.json()["full_name"] == "Senior Staff"
    assert promote.json()["role"] == "MANAGER"


def test_patch_user_with_explicit_null_role_should_not_500(
    client: TestClient,
    admin_tokens: dict,
    staff_tokens: dict,
) -> None:
    """Edge case: sending {"role": null} in PATCH must not trigger IntegrityError / 500."""
    staff_id = staff_tokens["user"]["id"]
    res = client.patch(
        f"/api/v1/users/{staff_id}",
        headers=auth_headers(admin_tokens["access_token"]),
        json={"role": None},
    )
    assert res.status_code in (200, 400, 422), f"Unexpected status {res.status_code}: {res.text}"
