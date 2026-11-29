from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.database import get_db
from app.main import create_app


def test_root_endpoint(client: TestClient) -> None:
    res = client.get("/")
    assert res.status_code == 200
    body = res.json()
    assert body["docs"] == "/docs"
    assert body["health"] == "/api/v1/health"


def test_health_connected(client: TestClient) -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "connected"}


def test_health_returns_503_when_db_unreachable() -> None:
    class _BrokenSession:
        def execute(self, *_args, **_kwargs):
            raise OperationalError("SELECT 1", {}, Exception("db down"))

    app = create_app()
    app.dependency_overrides[get_db] = lambda: _BrokenSession()
    with TestClient(app) as broken_client:
        res = broken_client.get("/api/v1/health")
    app.dependency_overrides.clear()

    assert res.status_code == 503
    assert "Database" in res.json()["detail"]
