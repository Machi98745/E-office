from __future__ import annotations

from datetime import timedelta
import uuid

from fastapi.testclient import TestClient
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, hash_refresh_token, utc_now
from app.models.refresh_token import RefreshToken
from app.models.user import User
from tests.conftest import auth_headers


def test_register_forces_staff_role_and_lowercases_email(client: TestClient) -> None:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "  New.Staff@EOffice.LOCAL  ",
            "password": "StrongPassword123!",
            "full_name": "  New Staff Member  ",
            "role": "ADMIN",  # Privilege escalation attempt — must be ignored
            "is_active": False,
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["refresh_token"]
    user = data["user"]
    assert user["email"] == "new.staff@eoffice.local"
    assert user["full_name"] == "New Staff Member"
    assert user["role"] == "STAFF"
    assert user["is_active"] is True
    assert "password_hash" not in user
    assert "password" not in user


def test_register_duplicate_case_insensitive_email_returns_409(client: TestClient) -> None:
    payload = {
        "email": "Duplicate.User@eoffice.local",
        "password": "Password123!",
        "full_name": "First User",
    }
    first = client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post(
        "/api/v1/auth/register",
        json={
            "email": "duplicate.user@EOFFICE.LOCAL",
            "password": "AnotherPassword123!",
            "full_name": "Second User",
        },
    )
    assert second.status_code == 409


def test_register_rejects_short_password_and_invalid_email(client: TestClient) -> None:
    short_pw = client.post(
        "/api/v1/auth/register",
        json={"email": "short@eoffice.local", "password": "1234567", "full_name": "Short"},
    )
    assert short_pw.status_code == 422

    bad_email = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "Password123!", "full_name": "Bad"},
    )
    assert bad_email.status_code == 422


def test_register_password_over_72_bytes_should_not_500(client: TestClient) -> None:
    """Edge case: schema allows max_length=128, but bcrypt>=4.2 rejects >72 bytes with ValueError."""
    long_password = "A" * 80
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "longpw@eoffice.local",
            "password": long_password,
            "full_name": "Long Password User",
        },
    )
    assert res.status_code in (201, 400, 422), f"Unexpected status {res.status_code}: {res.text}"


def test_login_valid_and_invalid_credentials(client: TestClient) -> None:
    ok = client.post(
        "/api/v1/auth/login",
        json={"email": "ADMIN@EOFFICE.LOCAL", "password": "Admin1234!"},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["user"]["email"] == "admin@eoffice.local"
    assert body["user"]["role"] == "ADMIN"
    assert "password_hash" not in body["user"]

    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@eoffice.local", "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401

    unknown_email = client.post(
        "/api/v1/auth/login",
        json={"email": "ghost@eoffice.local", "password": "Password123!"},
    )
    assert unknown_email.status_code == 401


def test_login_inactive_user_returns_403(client: TestClient, seeded_db: Session) -> None:
    staff = seeded_db.execute(select(User).where(User.email == "staff@eoffice.local")).scalar_one()
    staff.is_active = False
    seeded_db.commit()

    res = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@eoffice.local", "password": "Staff1234!"},
    )
    assert res.status_code == 403


def test_refresh_token_rotation_and_replay_rejection(client: TestClient) -> None:
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@eoffice.local", "password": "Staff1234!"},
    )
    assert login_res.status_code == 200
    old_refresh = login_res.json()["refresh_token"]

    # First refresh succeeds and rotates token
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert refreshed.status_code == 200
    new_refresh = refreshed.json()["refresh_token"]
    assert new_refresh != old_refresh

    # Replaying old revoked refresh token must fail with 401
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert replay.status_code == 401

    # Invalid refresh token fails with 401
    bogus = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-real-token"})
    assert bogus.status_code == 401


def test_refresh_expired_token_returns_401(client: TestClient, seeded_db: Session) -> None:
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@eoffice.local", "password": "Staff1234!"},
    )
    raw_refresh = login_res.json()["refresh_token"]
    token_row = seeded_db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_refresh))
    ).scalar_one()
    token_row.expires_at = utc_now() - timedelta(minutes=1)
    seeded_db.commit()

    res = client.post("/api/v1/auth/refresh", json={"refresh_token": raw_refresh})
    assert res.status_code == 401


def test_logout_revokes_refresh_token(client: TestClient) -> None:
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@eoffice.local", "password": "Staff1234!"},
    )
    tokens = login_res.json()

    logout_res = client.post(
        "/api/v1/auth/logout",
        headers=auth_headers(tokens["access_token"]),
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert logout_res.status_code == 200

    # Refresh token must no longer work
    after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert after_logout.status_code == 401


def test_logout_with_expired_access_token_and_valid_refresh_token_should_revoke(
    client: TestClient,
    seeded_db: Session,
) -> None:
    """Edge case: Frontend sends Authorization header (possibly expired) + refresh_token on logout."""
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@eoffice.local", "password": "Staff1234!"},
    )
    tokens = login_res.json()
    expired_access = create_access_token(
        subject=tokens["user"]["id"],
        role="STAFF",
        expires_delta=timedelta(seconds=-10),
    )

    logout_res = client.post(
        "/api/v1/auth/logout",
        headers=auth_headers(expired_access),
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert logout_res.status_code == 200, (
        f"Logout with expired access_token + valid refresh_token failed with {logout_res.status_code}"
    )

    after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert after_logout.status_code == 401


def test_me_endpoint_and_token_validation(client: TestClient, staff_tokens: dict) -> None:
    # Valid access token
    me = client.get("/api/v1/auth/me", headers=auth_headers(staff_tokens["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "staff@eoffice.local"
    assert "password_hash" not in me.json()

    # Missing token
    assert client.get("/api/v1/auth/me").status_code == 401

    # Refresh token used as access token must be rejected
    using_refresh = client.get(
        "/api/v1/auth/me",
        headers=auth_headers(staff_tokens["refresh_token"]),
    )
    assert using_refresh.status_code == 401

    # JWT with wrong type="refresh" must be rejected
    wrong_type_jwt = jwt.encode(
        {
            "sub": staff_tokens["user"]["id"],
            "role": "STAFF",
            "type": "refresh",
            "exp": int((utc_now() + timedelta(minutes=10)).timestamp()),
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    assert client.get("/api/v1/auth/me", headers=auth_headers(wrong_type_jwt)).status_code == 401

    # Expired access token
    expired_jwt = create_access_token(
        subject=staff_tokens["user"]["id"],
        role="STAFF",
        expires_delta=timedelta(seconds=-5),
    )
    assert client.get("/api/v1/auth/me", headers=auth_headers(expired_jwt)).status_code == 401

    # Forged signature
    forged_jwt = jwt.encode(
        {
            "sub": staff_tokens["user"]["id"],
            "role": "ADMIN",
            "type": "access",
            "exp": int((utc_now() + timedelta(minutes=10)).timestamp()),
        },
        "wrong-secret-key-not-matching-server-config",
        algorithm=settings.JWT_ALGORITHM,
    )
    assert client.get("/api/v1/auth/me", headers=auth_headers(forged_jwt)).status_code == 401

    # Non-existent user UUID in valid token
    ghost_jwt = create_access_token(subject=str(uuid.uuid4()), role="ADMIN")
    assert client.get("/api/v1/auth/me", headers=auth_headers(ghost_jwt)).status_code == 401
