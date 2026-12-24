import os
import secrets

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.db import connect, migrate
from app.main import app
from seeds.demo_notices import seed


@pytest.fixture(scope="session")
def seeded():
    schema = "fixture_" + secrets.token_hex(8)
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
        try:
            with pytest.MonkeyPatch.context() as env:
                env.setenv("PGOPTIONS", f"-c search_path={schema}")
                for key in ["READER_KEY", "WRITER_KEY"]:
                    env.setenv(key, secrets.token_hex(24))
                with connect() as db:
                    assert db.execute("select current_schema() s").fetchone()["s"] == schema
                    migrate(db)
                    ids = seed(db)
                yield ids
        finally:
            admin.execute(f"DROP SCHEMA {schema} CASCADE")


@pytest.fixture
def db(seeded):
    with connect() as conn:
        yield conn
        conn.rollback()


@pytest.fixture
def api(seeded):
    with TestClient(app) as client:
        yield client


@pytest.fixture
def read(seeded):
    return {"X-API-Key": os.environ["READER_KEY"]}


@pytest.fixture
def write(seeded):
    return {"X-API-Key": os.environ["WRITER_KEY"], "Idempotency-Key": secrets.token_hex(12)}


@pytest.fixture
def sample():
    return {
        "fictional_label": "Fictional Pine 100",
        "notice_type": "CP2000",
        "notice_date": "2026-11-25",
    }
