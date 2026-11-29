from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def test_leave_types_balances_submit_overlap_and_quota(
    client: TestClient,
    staff_tokens: dict,
) -> None:
    sh = auth_headers(staff_tokens["access_token"])

    types_res = client.get("/api/v1/leaves/types", headers=sh)
    assert types_res.status_code == 200
    leave_types = {lt["code"]: lt for lt in types_res.json()}
    assert {"ANNUAL", "SICK", "PERSONAL"}.issubset(leave_types.keys())
    personal_id = leave_types["PERSONAL"]["id"]  # max 6 days/year

    # Invalid date range (end < start) -> 400 or 422
    bad_dates = client.post(
        "/api/v1/leaves",
        headers=sh,
        json={
            "leave_type_id": personal_id,
            "start_date": "2026-06-10",
            "end_date": "2026-06-08",
            "reason": "Invalid dates",
        },
    )
    assert bad_dates.status_code in (400, 422)

    # Valid submit -> PENDING with auto-computed 2 days
    created = client.post(
        "/api/v1/leaves",
        headers=sh,
        json={
            "leave_type_id": personal_id,
            "start_date": "2026-06-10",
            "end_date": "2026-06-11",
            "reason": "Personal errands",
        },
    )
    assert created.status_code == 201, created.text
    leave = created.json()
    assert leave["status"] == "PENDING"
    assert float(leave["total_days"]) == 2.0

    # Overlap with existing PENDING leave -> 409 Conflict
    overlap = client.post(
        "/api/v1/leaves",
        headers=sh,
        json={
            "leave_type_id": personal_id,
            "start_date": "2026-06-11",
            "end_date": "2026-06-12",
            "reason": "Overlapping",
        },
    )
    assert overlap.status_code == 409

    # Exceeds remaining quota (4 days left, asking for 5) -> 400
    over_quota = client.post(
        "/api/v1/leaves",
        headers=sh,
        json={
            "leave_type_id": personal_id,
            "start_date": "2026-07-01",
            "end_date": "2026-07-05",
            "reason": "Too many days",
        },
    )
    assert over_quota.status_code == 400

    # Balance reflects 2 pending days
    balances = client.get("/api/v1/leaves/balances?year=2026", headers=sh)
    assert balances.status_code == 200
    personal_bal = next(b for b in balances.json() if b["leave_type"]["code"] == "PERSONAL")
    assert personal_bal["pending_days"] == 2.0
    assert personal_bal["remaining_days"] == 4.0


def test_leave_rbac_approval_self_guard_cancel_and_audit(
    client: TestClient,
    admin_tokens: dict,
    manager_tokens: dict,
    staff_tokens: dict,
) -> None:
    sh = auth_headers(staff_tokens["access_token"])
    mh = auth_headers(manager_tokens["access_token"])
    ah = auth_headers(admin_tokens["access_token"])

    types_res = client.get("/api/v1/leaves/types", headers=sh)
    annual_id = next(lt["id"] for lt in types_res.json() if lt["code"] == "ANNUAL")

    # Staff creates leave
    staff_leave = client.post(
        "/api/v1/leaves",
        headers=sh,
        json={
            "leave_type_id": annual_id,
            "start_date": "2026-08-03",
            "end_date": "2026-08-04",
            "reason": "Family trip",
        },
    )
    assert staff_leave.status_code == 201
    leave_id = staff_leave.json()["id"]

    # Staff cannot approve -> 403
    staff_decide = client.post(
        f"/api/v1/leaves/{leave_id}/decision",
        headers=sh,
        json={"decision": "APPROVED"},
    )
    assert staff_decide.status_code == 403

    # Manager approves subordinate's leave -> 200 APPROVED
    mgr_approve = client.post(
        f"/api/v1/leaves/{leave_id}/decision",
        headers=mh,
        json={"decision": "APPROVED", "comment": "Approved by ENG manager"},
    )
    assert mgr_approve.status_code == 200
    assert mgr_approve.json()["status"] == "APPROVED"
    assert mgr_approve.json()["approver_comment"] == "Approved by ENG manager"

    # Cannot decide again once approved -> 409
    decide_again = client.post(
        f"/api/v1/leaves/{leave_id}/decision",
        headers=mh,
        json={"decision": "REJECTED"},
    )
    assert decide_again.status_code == 409

    # Manager submits own leave -> cannot self-approve (403)
    mgr_leave = client.post(
        "/api/v1/leaves",
        headers=mh,
        json={
            "leave_type_id": annual_id,
            "start_date": "2026-09-01",
            "end_date": "2026-09-01",
            "reason": "Manager day off",
        },
    )
    assert mgr_leave.status_code == 201
    mgr_leave_id = mgr_leave.json()["id"]

    self_approve = client.post(
        f"/api/v1/leaves/{mgr_leave_id}/decision",
        headers=mh,
        json={"decision": "APPROVED"},
    )
    assert self_approve.status_code == 403

    # Manager cancels own pending leave -> CANCELLED
    cancelled = client.post(f"/api/v1/leaves/{mgr_leave_id}/cancel", headers=mh)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    # Audit logs recorded
    logs = client.get("/api/v1/audit-logs?entity_type=leave_request&limit=50", headers=ah)
    assert logs.status_code == 200
    actions = {item["action"] for item in logs.json()["items"]}
    assert {"LEAVE_CREATED", "LEAVE_APPROVED", "LEAVE_CANCELLED"}.issubset(actions)
