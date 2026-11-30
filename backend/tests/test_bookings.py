from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def test_rooms_list_and_admin_only_create(
    client: TestClient,
    admin_tokens: dict,
    staff_tokens: dict,
) -> None:
    ah = auth_headers(admin_tokens["access_token"])
    sh = auth_headers(staff_tokens["access_token"])

    rooms = client.get("/api/v1/rooms", headers=sh)
    assert rooms.status_code == 200
    assert len(rooms.json()) >= 3

    # Staff cannot create room -> 403
    staff_create = client.post(
        "/api/v1/rooms",
        headers=sh,
        json={"code": "MR-Z", "name": "Unauthorized Room", "capacity": 5},
    )
    assert staff_create.status_code == 403

    # Admin creates room -> 201, duplicate code -> 409
    admin_create = client.post(
        "/api/v1/rooms",
        headers=ah,
        json={
            "code": "MR-D",
            "name": "Innovation Lab",
            "location": "Floor 4",
            "capacity": 8,
            "equipment": ["Smart Board"],
        },
    )
    assert admin_create.status_code == 201
    assert admin_create.json()["code"] == "MR-D"

    dup = client.post(
        "/api/v1/rooms",
        headers=ah,
        json={"code": "MR-D", "name": "Duplicate", "capacity": 4},
    )
    assert dup.status_code == 409


def test_booking_create_overlap_409_adjacent_allowed_cancel_and_audit(
    client: TestClient,
    admin_tokens: dict,
    staff_tokens: dict,
) -> None:
    ah = auth_headers(admin_tokens["access_token"])
    sh = auth_headers(staff_tokens["access_token"])

    rooms = client.get("/api/v1/rooms", headers=sh).json()
    room_id = next(r["id"] for r in rooms if r["code"] == "ENG-301")

    # Create booking 09:00-10:00 UTC
    b1 = client.post(
        "/api/v1/bookings",
        headers=sh,
        json={
            "room_id": room_id,
            "title": "Morning Standup",
            "start_time": "2026-12-15T09:00:00Z",
            "end_time": "2026-12-15T10:00:00Z",
        },
    )
    assert b1.status_code == 201, b1.text
    b1_id = b1.json()["id"]

    # Overlapping booking 09:30-10:30 UTC -> 409 Conflict
    overlap = client.post(
        "/api/v1/bookings",
        headers=ah,
        json={
            "room_id": room_id,
            "title": "Conflicting Sync",
            "start_time": "2026-12-15T09:30:00Z",
            "end_time": "2026-12-15T10:30:00Z",
        },
    )
    assert overlap.status_code == 409

    # Adjacent booking 10:00-11:00 UTC -> 201 Created
    adjacent = client.post(
        "/api/v1/bookings",
        headers=ah,
        json={
            "room_id": room_id,
            "title": "Adjacent Review",
            "start_time": "2026-12-15T10:00:00Z",
            "end_time": "2026-12-15T11:00:00Z",
        },
    )
    assert adjacent.status_code == 201

    # Cancel first booking -> CANCELLED, then re-booking that slot succeeds
    cancel_res = client.post(f"/api/v1/bookings/{b1_id}/cancel", headers=sh)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "CANCELLED"

    rebook = client.post(
        "/api/v1/bookings",
        headers=ah,
        json={
            "room_id": room_id,
            "title": "Rebooked Slot",
            "start_time": "2026-12-15T09:00:00Z",
            "end_time": "2026-12-15T10:00:00Z",
        },
    )
    assert rebook.status_code == 201

    # Verify audit logs
    logs = client.get("/api/v1/audit-logs?entity_type=room_booking&limit=50", headers=ah)
    assert logs.status_code == 200
    actions = {item["action"] for item in logs.json()["items"]}
    assert {"BOOKING_CREATED", "BOOKING_CANCELLED"}.issubset(actions)
