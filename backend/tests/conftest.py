"""Tests run against a real PostgreSQL, in a separate database that is rebuilt each run."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from httpx2 import Response
from redis import Redis
from sqlalchemy import Engine, create_engine, make_url
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.jobs import read_document_job, send_password_reset_job
from app.main import app
from app.seed import LOCAL_PASSWORD, MANAGER, seed
from app.settings import Settings, get_settings

PDF = b"%PDF-1.7 a small file for tests"
# The tests count sign in tries here, and never touch the counters of the running app.
TEST_REDIS_URL = Settings().redis_url.removesuffix("/0") + "/15"


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = make_url(Settings().database_url)
    test_name = f"{url.database}_test"
    server = url.set(drivername="postgresql", database="postgres")
    with psycopg.connect(server.render_as_string(hide_password=False), autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{test_name}" WITH (FORCE)')
        conn.execute(f'CREATE DATABASE "{test_name}"')
    return url.set(database=test_name).render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def alembic_config(test_database_url: str) -> Config:
    config = Config("alembic.ini")
    config.attributes["database_url"] = test_database_url
    return config


@pytest.fixture(scope="session")
def engine(test_database_url: str, alembic_config: Config) -> Iterator[Engine]:
    command.upgrade(alembic_config, "head")
    engine = create_engine(test_database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """A session whose changes are undone after each test."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def queue(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The documents that were sent to the worker. Nothing reads them during a test."""
    sent: list[str] = []
    monkeypatch.setattr(read_document_job, "send", sent.append)
    return sent


@pytest.fixture
def reset_queue(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The emails that asked for a new password."""
    sent: list[str] = []
    monkeypatch.setattr(send_password_reset_job, "send", sent.append)
    return sent


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(upload_dir=tmp_path, max_upload_mb=1, redis_url=TEST_REDIS_URL)


@pytest.fixture
def visitor(
    db: Session, settings: Settings, queue: list[str], reset_queue: list[str]
) -> Iterator[TestClient]:
    """The API with the test stores and the local accounts. Nobody is signed in."""
    seed(db)
    with Redis.from_url(TEST_REDIS_URL) as redis:
        redis.flushdb()
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def client(visitor: TestClient) -> TestClient:
    """The same, signed in as the local manager."""
    assert sign_in(visitor, MANAGER).status_code == 200
    return visitor


def sign_in(client: TestClient, email: str, password: str = LOCAL_PASSWORD) -> Response:
    return client.post("/api/v1/auth/sign-in", json={"email": email, "password": password})


def upload(
    client: TestClient, content: bytes = PDF, filename: str = "Vagai SRS.pdf", **fields: Any
) -> Response:
    data = {"name": "Vagai", "start_date": "2027-01-01", "deadline": "2027-01-22"} | fields
    return client.post("/api/v1/projects", data=data, files={"file": (filename, content)})
