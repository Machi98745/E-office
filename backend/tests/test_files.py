from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.conftest import auth_headers

VALID_PDF = b"%PDF-1.4\n1 0 obj <<>> endobj\n%%EOF\n"
VALID_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
VALID_JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 32


def test_file_upload_requires_authentication(client: TestClient) -> None:
    res = client.post(
        "/api/v1/files/upload",
        files={"file": ("doc.pdf", VALID_PDF, "application/pdf")},
    )
    assert res.status_code == 401


def test_file_upload_and_download_pdf_png_jpeg_and_audit_log(
    client: TestClient,
    admin_tokens: dict,
    staff_tokens: dict,
) -> None:
    sh = auth_headers(staff_tokens["access_token"])
    ah = auth_headers(admin_tokens["access_token"])

    samples = [
        ("memo.pdf", VALID_PDF, "application/pdf"),
        ("scan.png", VALID_PNG, "image/png"),
        ("photo.jpg", VALID_JPG, "image/jpeg"),
    ]
    for filename, content, expected_ct in samples:
        up = client.post(
            "/api/v1/files/upload",
            headers=sh,
            files={"file": (filename, content, expected_ct)},
        )
        assert up.status_code == 201, up.text
        data = up.json()
        assert data["original_name"] == filename
        assert data["content_type"] == expected_ct
        assert data["size"] == len(content)
        assert data["file_url"].startswith("/api/v1/files/")

        # Unauthenticated download must fail with 401
        unauth_dl = client.get(data["file_url"])
        assert unauth_dl.status_code == 401

        # Authenticated download returns inline + nosniff
        dl = client.get(data["file_url"], headers=sh)
        assert dl.status_code == 200
        assert dl.content == content
        assert dl.headers["content-type"].startswith(expected_ct)
        assert "inline" in dl.headers.get("content-disposition", "").lower()
        assert dl.headers.get("x-content-type-options") == "nosniff"

    # Verify FILE_UPLOADED audit log entries
    logs = client.get("/api/v1/audit-logs?action=FILE_UPLOADED&limit=20", headers=ah)
    assert logs.status_code == 200
    assert logs.json()["total"] >= 3


def test_file_upload_validation_rejects_bad_ext_spoofed_magic_empty_and_oversize(
    client: TestClient,
    staff_tokens: dict,
) -> None:
    sh = auth_headers(staff_tokens["access_token"])

    # Disallowed extension
    bad_ext = client.post(
        "/api/v1/files/upload",
        headers=sh,
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Spoofed PDF extension with non-PDF bytes
    spoofed = client.post(
        "/api/v1/files/upload",
        headers=sh,
        files={"file": ("fake.pdf", b"<html>not a pdf</html>", "application/pdf")},
    )
    assert spoofed.status_code == 400

    # Empty file
    empty = client.post(
        "/api/v1/files/upload",
        headers=sh,
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty.status_code == 400

    # Oversize (> 10 MB)
    oversize_bytes = b"%PDF-" + (b"0" * settings.MAX_UPLOAD_SIZE_BYTES)
    oversize = client.post(
        "/api/v1/files/upload",
        headers=sh,
        files={"file": ("huge.pdf", oversize_bytes, "application/pdf")},
    )
    assert oversize.status_code == 413


def test_file_download_blocks_path_traversal_and_returns_404_for_missing(
    client: TestClient,
    staff_tokens: dict,
) -> None:
    sh = auth_headers(staff_tokens["access_token"])

    # Invalid stored name / traversal attempt
    bad_name = client.get("/api/v1/files/..%2F..%2Fetc%2Fpasswd.pdf", headers=sh)
    assert bad_name.status_code in (400, 404)

    bad_chars = client.get("/api/v1/files/not_valid_UPPER.pdf", headers=sh)
    assert bad_chars.status_code == 400

    # Valid UUID format but non-existent file -> 404
    missing = client.get(
        "/api/v1/files/22222222-2222-4222-8222-222222222222.pdf",
        headers=sh,
    )
    assert missing.status_code == 404
