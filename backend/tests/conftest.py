"""Shared fixtures for the API (integration) tests.

The tests never touch the development database. A throwaway database
`<dev name>_test` is dropped and rebuilt from the migrations and seed files at
the start of every test session, so each run starts from the same known data:
tenant 1 (Acme, Enterprise) with the demo vendors, quotes, RFQs and one user per role.

Unit tests (ranking, normaliser, extractor) do not use these fixtures.
"""

import os
import re
from pathlib import Path

import psycopg
import pytest
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
DEV_URL = os.getenv("DATABASE_URL") or dotenv_values(ROOT / ".env").get("DATABASE_URL", "")
TEST_DB = re.sub(r"/([^/?]+)(\?|$)", r"/\1_test\2", DEV_URL.replace("+psycopg", ""))
TEST_DB_NAME = re.search(r"/([^/?]+)(?:\?|$)", TEST_DB).group(1)

# Point the application at the test database BEFORE app.database is imported.
os.environ["DATABASE_URL"] = TEST_DB
os.environ.setdefault("JWT_SECRET", "test-secret-not-used-anywhere-else")

PASSWORD = "TestPassword#123"


def _admin_url() -> str:
    return re.sub(r"/[^/?]+(\?|$)", r"/postgres\1", TEST_DB)


@pytest.fixture(scope="session")
def database():
    """Create a fresh test database and load migrations + seeds into it."""
    with psycopg.connect(_admin_url(), autocommit=True) as admin:
        admin.execute(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}" WITH (FORCE)')
        admin.execute(f'CREATE DATABASE "{TEST_DB_NAME}"')

    from scripts.migrate import apply_migrations, apply_seeds
    with psycopg.connect(TEST_DB, autocommit=True) as conn:
        apply_migrations(conn)
        apply_seeds(conn)

    from app.database import SessionLocal
    from scripts.create_user import upsert
    db = SessionLocal()
    for role in ("admin", "procurement", "sales", "executive"):
        upsert(db, f"{role}@test.example", f"Test {role.title()}", role, PASSWORD)
    db.commit()
    db.close()
    yield TEST_DB


@pytest.fixture(scope="session")
def client(database):
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c


def _login(client, email: str) -> dict:
    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def auth(client):
    """auth['admin'] etc. -> headers for each role of tenant 1."""
    return {role: _login(client, f"{role}@test.example") for role in ("admin", "procurement", "sales", "executive")}


@pytest.fixture(scope="session")
def login(client):
    return lambda email: _login(client, email)


@pytest.fixture(scope="session")
def password():
    return PASSWORD
