import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Configure isolated temporary database, storage, and backup folders BEFORE importing app
_TMP_DIR = tempfile.TemporaryDirectory()
_TMP_PATH = Path(_TMP_DIR.name)
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_PATH / 'test_akkad.db'}"
os.environ["STORAGE_ROOT"] = str(_TMP_PATH / "storage")
os.environ["BACKUP_ROOT"] = str(_TMP_PATH / "backups")

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed_service import seed_core_reference_data  # noqa: E402


@pytest.fixture()
def db_engine(tmp_path):
    db_file = tmp_path / "case.db"
    os.environ["STORAGE_ROOT"] = str(tmp_path / "storage")
    os.environ["BACKUP_ROOT"] = str(tmp_path / "backups")
    from app.core.config import settings

    settings.DATABASE_URL = f"sqlite:///{db_file}"
    settings.STORAGE_ROOT = str(tmp_path / "storage")
    settings.BACKUP_ROOT = str(tmp_path / "backups")

    eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False}, future=True)

    @event.listens_for(eng, "connect")
    def _fk(conn, _rec):
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def db_session(db_engine):
    Session = sessionmaker(bind=db_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    db = Session()
    seed_core_reference_data(db)
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(db_engine):
    Session = sessionmaker(bind=db_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    seed_db = Session()
    seed_core_reference_data(seed_db)
    seed_db.close()

    def _override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login_as(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(client: TestClient) -> dict[str, str]:
    return login_as(client, "admin", "Admin@2026!")
