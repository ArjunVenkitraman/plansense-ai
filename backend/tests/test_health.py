from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.settings import Settings, get_settings


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_health_says_the_api_is_running(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_checks_every_store(client: TestClient) -> None:
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"postgres": "ok", "redis": "ok", "qdrant": "ok"}


@pytest.mark.parametrize(
    ("setting", "address", "store"),
    [
        ("database_url", "postgresql+psycopg://nobody@127.0.0.1:1/none", "postgres"),
        ("redis_url", "redis://127.0.0.1:1/0", "redis"),
        ("qdrant_url", "http://127.0.0.1:1", "qdrant"),
    ],
)
def test_ready_names_the_store_that_is_down(
    client: TestClient, setting: str, address: str, store: str
) -> None:
    broken = Settings().model_copy(update={setting: address})
    app.dependency_overrides[get_settings] = lambda: broken

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    expected = {"postgres": "ok", "redis": "ok", "qdrant": "ok"} | {store: "down"}
    assert response.json() == expected
