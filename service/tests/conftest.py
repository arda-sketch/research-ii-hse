import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.db import session
from app.main import app
from app.models import Base
from app.seed import seed


@pytest.fixture(scope="module")
def database():
    patch = pytest.MonkeyPatch()
    for key in ["JWT_SECRET", "DEMO_PASSWORD", "POSTGRES_PASSWORD"]:
        patch.setenv(key, secrets.token_hex(32))
    patch.setenv("DEMO_USER", "tester")
    patch.setenv("TOKEN_MINUTES", "30")
    settings.cache_clear()
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        seed(db)
    yield engine
    engine.dispose()
    settings.cache_clear()
    patch.undo()


@pytest.fixture
def client(database):
    with database.connect() as conn:
        transaction = conn.begin()

        def override():
            with Session(bind=conn) as db:
                yield db

        app.dependency_overrides[session] = override
        try:
            with TestClient(app) as c:
                yield c
        finally:
            app.dependency_overrides.clear()
            transaction.rollback()


@pytest.fixture
def auth(client):
    cfg = settings()
    resp = client.post(
        "/auth/login",
        data={"username": cfg.demo_user, "password": cfg.demo_password.get_secret_value()},
    )
    assert resp.status_code == 200
    return {"Authorization": "Bearer " + resp.json()["access_token"]}
