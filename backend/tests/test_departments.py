from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def test_list_departments_requires_auth_and_returns_seeded(
    client: TestClient,
    staff_tokens: dict,
) -> None:
    assert client.get("/api/v1/departments").status_code == 401

    res = client.get("/api/v1/departments", headers=auth_headers(staff_tokens["access_token"]))
    assert res.status_code == 200
    codes = {d["code"] for d in res.json()}
    assert {"PRES", "FENG", "FSCI", "REG", "FIN", "OIT"}.issubset(codes)


def test_create_department_admin_only_and_duplicate_conflict(
    client: TestClient,
    admin_tokens: dict,
    manager_tokens: dict,
    staff_tokens: dict,
) -> None:
    payload = {"code": "  ops ", "name": "  Operations "}

    assert (
        client.post(
            "/api/v1/departments",
            headers=auth_headers(staff_tokens["access_token"]),
            json=payload,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/departments",
            headers=auth_headers(manager_tokens["access_token"]),
            json=payload,
        ).status_code
        == 403
    )

    created = client.post(
        "/api/v1/departments",
        headers=auth_headers(admin_tokens["access_token"]),
        json=payload,
    )
    assert created.status_code == 201
    assert created.json()["code"] == "OPS"
    assert created.json()["name"] == "Operations"

    # Duplicate code (case-insensitive normalization -> OPS) returns 409
    dup = client.post(
        "/api/v1/departments",
        headers=auth_headers(admin_tokens["access_token"]),
        json={"code": "ops", "name": "Another Operations"},
    )
    assert dup.status_code == 409
