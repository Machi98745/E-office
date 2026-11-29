from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.services.audit_service import sanitize_audit_payload
from tests.conftest import auth_headers


def test_audit_logs_admin_only(
    client: TestClient,
    admin_tokens: dict,
    manager_tokens: dict,
    staff_tokens: dict,
) -> None:
    assert client.get("/api/v1/audit-logs").status_code == 401
    assert (
        client.get(
            "/api/v1/audit-logs",
            headers=auth_headers(staff_tokens["access_token"]),
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/audit-logs",
            headers=auth_headers(manager_tokens["access_token"]),
        ).status_code
        == 403
    )

    ok = client.get(
        "/api/v1/audit-logs",
        headers=auth_headers(admin_tokens["access_token"]),
    )
    assert ok.status_code == 200
    body = ok.json()
    assert "items" in body and "total" in body
    assert body["total"] >= 1


def test_audit_logs_capture_actions_filter_paginate_and_never_leak_secrets(
    client: TestClient,
    admin_tokens: dict,
) -> None:
    # Trigger AUTH_REGISTER
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "audit.check@eoffice.local",
            "password": "SuperSecretPassword99!",
            "full_name": "Audit Check User",
        },
    )
    assert reg.status_code == 201
    reg_data = reg.json()

    # Trigger DEPARTMENT_CREATED
    dept = client.post(
        "/api/v1/departments",
        headers=auth_headers(admin_tokens["access_token"]),
        json={"code": "LEGAL", "name": "Legal Affairs"},
    )
    assert dept.status_code == 201

    # Trigger USER_UPDATED
    upd = client.patch(
        f"/api/v1/users/{reg_data['user']['id']}",
        headers=auth_headers(admin_tokens["access_token"]),
        json={"full_name": "Audit Check Updated"},
    )
    assert upd.status_code == 200

    # Trigger AUTH_LOGOUT
    logout = client.post(
        "/api/v1/auth/logout",
        headers=auth_headers(reg_data["access_token"]),
        json={"refresh_token": reg_data["refresh_token"]},
    )
    assert logout.status_code == 200

    # Fetch all logs as admin
    res = client.get(
        "/api/v1/audit-logs?limit=200&offset=0",
        headers=auth_headers(admin_tokens["access_token"]),
    )
    assert res.status_code == 200
    payload = res.json()
    actions = {item["action"] for item in payload["items"]}
    assert {
        "AUTH_LOGIN",
        "AUTH_REGISTER",
        "DEPARTMENT_CREATED",
        "USER_UPDATED",
        "AUTH_LOGOUT",
    }.issubset(actions)

    # Verify zero secret leakage in serialized audit logs
    raw_dump = json.dumps(payload).lower()
    for forbidden in (
        "supersecretpassword99!",
        "admin1234!",
        "password_hash",
        reg_data["access_token"].lower(),
        reg_data["refresh_token"].lower(),
    ):
        assert forbidden not in raw_dump

    # Filter by action
    filtered = client.get(
        "/api/v1/audit-logs?action=DEPARTMENT_CREATED&entity_type=department",
        headers=auth_headers(admin_tokens["access_token"]),
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["action"] == "DEPARTMENT_CREATED"

    # Pagination
    page1 = client.get(
        "/api/v1/audit-logs?limit=2&offset=0",
        headers=auth_headers(admin_tokens["access_token"]),
    )
    page2 = client.get(
        "/api/v1/audit-logs?limit=2&offset=2",
        headers=auth_headers(admin_tokens["access_token"]),
    )
    assert page1.status_code == 200 and page2.status_code == 200
    assert len(page1.json()["items"]) == 2
    ids1 = {i["id"] for i in page1.json()["items"]}
    ids2 = {i["id"] for i in page2.json()["items"]}
    assert ids1.isdisjoint(ids2)


def test_sanitize_audit_payload_strips_nested_sensitive_keys() -> None:
    dirty = {
        "email": "user@eoffice.local",
        "password": "plain",
        "password_hash": "$2b$12$...",
        "nested": {
            "access_token": "jwt.abc.def",
            "refresh_token": "raw-refresh",
            "api_key": "secret-key",
            "safe": "ok",
        },
    }
    cleaned = sanitize_audit_payload(dirty)
    assert cleaned == {"email": "user@eoffice.local", "nested": {"safe": "ok"}}
