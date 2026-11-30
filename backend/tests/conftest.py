from __future__ import annotations

from collections.abc import Generator
from typing import Any

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.db_seed import seed_database
from app.main import create_app
import app.models  # noqa: F401


@pytest.fixture(autouse=True)
def _isolate_upload_dir(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
        class_=Session,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def seeded_db(db_session: Session) -> Session:
    seed_database(db_session)
    return db_session


@pytest.fixture()
def client(seeded_db: Session) -> Generator[TestClient, None, None]:
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        try:
            yield seeded_db
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def login_and_get_tokens(client: TestClient, email: str, password: str) -> dict[str, Any]:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return res.json()


def auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture()
def admin_tokens(client: TestClient) -> dict[str, Any]:
    return login_and_get_tokens(client, "admin@eoffice.local", "Admin1234!")


@pytest.fixture()
def manager_tokens(client: TestClient) -> dict[str, Any]:
    return login_and_get_tokens(client, "manager@eoffice.local", "Manager1234!")


@pytest.fixture()
def dean_tokens(client: TestClient) -> dict[str, Any]:
    return login_and_get_tokens(client, "dean@eoffice.local", "Dean1234!")


@pytest.fixture()
def staff_tokens(client: TestClient) -> dict[str, Any]:
    return login_and_get_tokens(client, "staff@eoffice.local", "Staff1234!")
