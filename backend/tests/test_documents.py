from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def test_document_auto_numbering_and_list_filters(
    client: TestClient,
    staff_tokens: dict,
    manager_tokens: dict,
) -> None:
    sh = auth_headers(staff_tokens["access_token"])
    mgr_id = manager_tokens["user"]["id"]

    # Create 2 consecutive INTERNAL documents -> ภายใน-YYYY-0001, ภายใน-YYYY-0002 (BE year)
    r1 = client.post(
        "/api/v1/documents",
        headers=sh,
        json={
            "doc_type": "INTERNAL",
            "title": "Internal Memo Alpha",
            "description": "Quarterly sync notes",
            "priority": "VERY_URGENT",
            "confidentiality": "CONFIDENTIAL",
            "status": "DRAFT",
            "recipient_user_ids": [mgr_id],
        },
    )
    assert r1.status_code == 201, r1.text
    d1 = r1.json()
    assert d1["doc_number"].startswith("ภายใน-")
    assert d1["doc_number"].endswith("-0001")
    assert d1["official_book_no"]
    assert d1["priority"] == "VERY_URGENT"
    assert d1["confidentiality"] == "CONFIDENTIAL"
    assert d1["status"] == "DRAFT"
    assert len(d1["recipients"]) == 1

    r2 = client.post(
        "/api/v1/documents",
        headers=sh,
        json={
            "doc_type": "INTERNAL",
            "title": "Internal Memo Beta",
            "priority": "NORMAL",
            "status": "SENT",
        },
    )
    assert r2.status_code == 201, r2.text
    d2 = r2.json()
    assert d2["doc_number"].startswith("ภายใน-")
    assert d2["doc_number"].endswith("-0002")
    assert d2["doc_number"] != d1["doc_number"]

    # Filter by priority & search query
    filtered = client.get("/api/v1/documents?priority=VERY_URGENT&q=Alpha", headers=sh)
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["id"] == d1["id"]


def test_document_send_recipient_actions_status_and_audit(
    client: TestClient,
    admin_tokens: dict,
    manager_tokens: dict,
    staff_tokens: dict,
) -> None:
    sh = auth_headers(staff_tokens["access_token"])
    mh = auth_headers(manager_tokens["access_token"])
    ah = auth_headers(admin_tokens["access_token"])
    mgr_id = manager_tokens["user"]["id"]
    admin_id = admin_tokens["user"]["id"]

    created = client.post(
        "/api/v1/documents",
        headers=sh,
        json={
            "doc_type": "OUTGOING",
            "title": "Vendor Proposal",
            "status": "DRAFT",
            "external_org": "Acme Corp",
        },
    )
    assert created.status_code == 201
    doc_id = created.json()["id"]
    assert created.json()["doc_number"].startswith("ส่ง-")

    # Send document to Manager
    sent = client.post(
        f"/api/v1/documents/{doc_id}/send",
        headers=sh,
        json={"recipient_user_ids": [mgr_id]},
    )
    assert sent.status_code == 200
    assert sent.json()["status"] == "SENT"
    assert len(sent.json()["recipients"]) == 1

    # Manager marks READ -> doc becomes RECEIVED
    read_res = client.post(
        f"/api/v1/documents/{doc_id}/recipients/action",
        headers=mh,
        json={"action": "READ", "note": "Reviewing"},
    )
    assert read_res.status_code == 200
    assert read_res.json()["status"] == "RECEIVED"

    # Manager forwards to Admin
    fwd_res = client.post(
        f"/api/v1/documents/{doc_id}/recipients/action",
        headers=mh,
        json={"action": "FORWARDED", "note": "For admin review", "forward_to_user_ids": [admin_id]},
    )
    assert fwd_res.status_code == 200
    assert len(fwd_res.json()["recipients"]) == 2

    # Both Manager and Admin acknowledge -> doc becomes COMPLETED
    assert (
        client.post(
            f"/api/v1/documents/{doc_id}/recipients/action",
            headers=mh,
            json={"action": "ACKNOWLEDGED"},
        ).status_code
        == 200
    )
    ack_admin = client.post(
        f"/api/v1/documents/{doc_id}/recipients/action",
        headers=ah,
        json={"action": "ACKNOWLEDGED"},
    )
    assert ack_admin.status_code == 200
    assert ack_admin.json()["status"] == "COMPLETED"

    # Update status to ARCHIVED
    archived = client.post(
        f"/api/v1/documents/{doc_id}/status",
        headers=ah,
        json={"status": "ARCHIVED"},
    )
    assert archived.status_code == 200
    assert archived.json()["status"] == "ARCHIVED"

    # Verify audit logs recorded
    logs = client.get("/api/v1/audit-logs?entity_type=document&limit=50", headers=ah)
    assert logs.status_code == 200
    actions = {item["action"] for item in logs.json()["items"]}
    assert {"DOC_CREATED", "DOC_SENT", "DOC_RECIPIENT_ACTION", "DOC_STATUS_UPDATED"}.issubset(
        actions
    )
