"""Test configuration.

Default: an isolated SQLite file seeded once per session (fast, no services).
Set SC_TEST_DATABASE_URL=postgresql+psycopg://... to run the same suite on
PostgreSQL + pgvector.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_tmp = tempfile.mkdtemp(prefix="sc_test_")
os.environ.update({
    "SC_ENVIRONMENT": "test",
    "SC_DATABASE_URL": os.environ.get("SC_TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.db"),
    "SC_LLM_PROVIDER": "none",
    "SC_EMBEDDING_PROVIDER": "hash",
    "SC_BCRYPT_ROUNDS": "4",
    "SC_STORAGE_DIR": f"{_tmp}/storage",
    "SC_DATA_MODE": "demo",
    "SC_CRAWLER_MIN_DELAY_SECONDS": "0",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import Base, SessionLocal, get_engine, init_db  # noqa: E402
from app.seed import demo_data  # noqa: E402
from app.seed.seed import seed_candidate_sources, seed_demo, seed_reference  # noqa: E402
from app.services.llm.provider import NullProvider, set_providers  # noqa: E402

PASSWORD = demo_data.DEMO_PASSWORD


@pytest.fixture(scope="session", autouse=True)
def seeded_db():
    eng = get_engine()
    Base.metadata.drop_all(eng)
    init_db()
    db = SessionLocal()
    seed_reference(db)
    seed_candidate_sources(db)
    db.commit()
    seed_demo(db)
    db.close()
    yield


@pytest.fixture(autouse=True)
def null_llm():
    set_providers(llm=NullProvider())
    yield
    set_providers(llm=NullProvider())


@pytest.fixture
def db():
    s = SessionLocal()
    yield s
    s.close()


@pytest.fixture(scope="session")
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


def auth_headers(client, email: str, password: str = PASSWORD) -> dict:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def ananya(client):
    return auth_headers(client, "ananya.demo@startupconnect.example")


@pytest.fixture
def meera(client):
    return auth_headers(client, "meera.demo@startupconnect.example")


@pytest.fixture
def arjun(client):
    return auth_headers(client, "arjun.demo@startupconnect.example")


@pytest.fixture
def admin(client):
    return auth_headers(client, "admin@startupconnect.example")


@pytest.fixture
def reviewer(client):
    return auth_headers(client, "reviewer@startupconnect.example")


@pytest.fixture
def inst_admin(client):
    return auth_headers(client, "incubation@startupconnect.example")
