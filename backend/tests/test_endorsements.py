from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def test_two_step_endorsement_order_rbac_dashboard_and_audit(
    client: TestClient,
    admin_tokens: dict,
    manager_tokens: dict,
    dean_tokens: dict,
    staff_tokens: dict,
) -> None:
    sh = auth_headers(staff_tokens["access_token"])
    mh = auth_headers(manager_tokens["access_token"])
    dh = auth_headers(dean_tokens["access_token"])
    ah = auth_headers(admin_tokens["access_token"])

    mgr_id = manager_tokens["user"]["id"]
    dean_id = dean_tokens["user"]["id"]

    # Staff creates internal memo with 2-step endorsement chain: Manager -> Dean
    created = client.post(
        "/api/v1/documents",
        headers=sh,
        json={
            "doc_type": "INTERNAL",
            "title": "ขออนุมัติงบประมาณห้องปฏิบัติการ AI",
            "priority": "VERY_URGENT",
            "confidentiality": "NORMAL",
            "status": "SENT",
            "endorser_user_ids": [mgr_id, dean_id],
        },
    )
    assert created.status_code == 201, created.text
    doc = created.json()
    doc_id = doc["id"]
    assert doc["status"] == "PENDING_APPROVAL"
    assert len(doc["endorsements"]) == 2
    step1, step2 = doc["endorsements"][0], doc["endorsements"][1]
    assert step1["step_order"] == 1 and step1["signer_id"] == mgr_id
    assert step2["step_order"] == 2 and step2["signer_id"] == dean_id

    # Dashboard summary: Manager has 1 pending endorsement, Dean has 0 (blocked by step 1)
    assert client.get("/api/v1/dashboard/summary", headers=mh).json()["pending_endorsements_count"] == 1
    assert client.get("/api/v1/dashboard/summary", headers=dh).json()["pending_endorsements_count"] == 0

    # Wrong signer (Staff tries to act on step 1) -> 403
    wrong_signer = client.post(
        f"/api/v1/documents/{doc_id}/endorsements/{step1['id']}/action",
        headers=sh,
        json={"action": "ENDORSED", "comment": "Self endorse"},
    )
    assert wrong_signer.status_code == 403

    # Out-of-order guard: Dean tries to approve step 2 before step 1 -> 409 Conflict
    skip_step = client.post(
        f"/api/v1/documents/{doc_id}/endorsements/{step2['id']}/action",
        headers=dh,
        json={"action": "APPROVED", "comment": "Skipping step 1"},
    )
    assert skip_step.status_code == 409

    # Step 1: Manager endorses -> doc remains PENDING_APPROVAL
    endorsed = client.post(
        f"/api/v1/documents/{doc_id}/endorsements/{step1['id']}/action",
        headers=mh,
        json={"action": "ENDORSED", "comment": "เห็นควรอนุมัติ เสนอคณบดีพิจารณา"},
    )
    assert endorsed.status_code == 200, endorsed.text
    assert endorsed.json()["status"] == "PENDING_APPROVAL"
    assert endorsed.json()["endorsements"][0]["action"] == "ENDORSED"

    # Now Dean has 1 pending endorsement on Dashboard
    assert client.get("/api/v1/dashboard/summary", headers=dh).json()["pending_endorsements_count"] == 1

    # Duplicate action on already-processed step 1 -> 409
    dup_step1 = client.post(
        f"/api/v1/documents/{doc_id}/endorsements/{step1['id']}/action",
        headers=mh,
        json={"action": "ENDORSED"},
    )
    assert dup_step1.status_code == 409

    # Step 2: Dean approves -> doc becomes COMPLETED
    approved = client.post(
        f"/api/v1/documents/{doc_id}/endorsements/{step2['id']}/action",
        headers=dh,
        json={"action": "APPROVED", "comment": "อนุมัติตามเสนอ"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "COMPLETED"
    assert approved.json()["endorsements"][1]["action"] == "APPROVED"

    # Dashboard pending_endorsements_count for Dean returns to 0
    assert client.get("/api/v1/dashboard/summary", headers=dh).json()["pending_endorsements_count"] == 0

    # Verify Audit Logs
    logs = client.get("/api/v1/audit-logs?entity_type=document&limit=50", headers=ah)
    assert logs.status_code == 200
    actions = {item["action"] for item in logs.json()["items"]}
    assert {"DOC_CREATED", "DOC_ENDORSED", "DOC_APPROVED"}.issubset(actions)


def test_endorsement_returned_and_rejected_transitions(
    client: TestClient,
    admin_tokens: dict,
    manager_tokens: dict,
    staff_tokens: dict,
) -> None:
    sh = auth_headers(staff_tokens["access_token"])
    mh = auth_headers(manager_tokens["access_token"])
    ah = auth_headers(admin_tokens["access_token"])
    mgr_id = manager_tokens["user"]["id"]

    # Case A: RETURNED -> DRAFT
    doc_a = client.post(
        "/api/v1/documents",
        headers=sh,
        json={
            "doc_type": "INTERNAL",
            "title": "บันทึกข้อความรอแก้ไข",
            "status": "SENT",
            "endorser_user_ids": [mgr_id],
        },
    ).json()
    ret = client.post(
        f"/api/v1/documents/{doc_a['id']}/endorsements/{doc_a['endorsements'][0]['id']}/action",
        headers=mh,
        json={"action": "RETURNED", "comment": "กรุณาแนบใบเสนอราคาเพิ่ม"},
    )
    assert ret.status_code == 200
    assert ret.json()["status"] == "DRAFT"

    # Case B: REJECTED -> REJECTED
    doc_b = client.post(
        "/api/v1/documents",
        headers=sh,
        json={
            "doc_type": "INTERNAL",
            "title": "บันทึกข้อความไม่อนุมัติ",
            "status": "SENT",
            "endorser_user_ids": [mgr_id],
        },
    ).json()
    rej = client.post(
        f"/api/v1/documents/{doc_b['id']}/endorsements/{doc_b['endorsements'][0]['id']}/action",
        headers=mh,
        json={"action": "REJECTED", "comment": "งบประมาณเกินวงเงิน"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"

    logs = client.get("/api/v1/audit-logs?entity_type=document&limit=50", headers=ah)
    actions = {item["action"] for item in logs.json()["items"]}
    assert {"DOC_RETURNED", "DOC_REJECTED"}.issubset(actions)
