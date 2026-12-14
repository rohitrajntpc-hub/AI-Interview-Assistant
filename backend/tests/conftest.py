import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ["AI_MODE"] = "mock"
os.environ.setdefault("JWT_SECRET", "isolated-tests-secret-1234567890-abcdef")

from app.database import get_db
from app.main import app
from app.models import Base


@pytest.fixture
def client(tmp_path, monkeypatch):
    from app.core import settings

    for name in ("upload_dir", "report_dir", "log_dir"):
        monkeypatch.setattr(settings, name, tmp_path / name)
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def activate_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)

    def local_db():
        with Session(engine, expire_on_commit=False) as db:
            yield db

    app.dependency_overrides[get_db] = local_db
    with TestClient(app, client=(uuid4().hex, 50000)) as client:
        yield client
    app.dependency_overrides.clear()
    engine.dispose()
