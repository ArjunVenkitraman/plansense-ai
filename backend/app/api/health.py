from collections.abc import Callable
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from qdrant_client import QdrantClient
from redis import Redis
from sqlalchemy import make_url

from app.settings import Settings, get_settings

router = APIRouter(prefix="/health", tags=["health"])

TIMEOUT_SECONDS = 2


class Health(BaseModel):
    status: Literal["ok"] = "ok"


StoreStatus = Literal["ok", "down"]


class Readiness(BaseModel):
    postgres: StoreStatus
    redis: StoreStatus
    qdrant: StoreStatus


def _ping_postgres(database_url: str) -> None:
    url = make_url(database_url).set(drivername="postgresql")
    address = url.render_as_string(hide_password=False)
    with psycopg.connect(address, connect_timeout=TIMEOUT_SECONDS) as connection:
        connection.execute("SELECT 1")


def _ping_redis(redis_url: str) -> None:
    with Redis.from_url(
        redis_url, socket_connect_timeout=TIMEOUT_SECONDS, socket_timeout=TIMEOUT_SECONDS
    ) as client:
        client.ping()


def _ping_qdrant(qdrant_url: str) -> None:
    client = QdrantClient(url=qdrant_url, timeout=TIMEOUT_SECONDS, check_compatibility=False)
    try:
        client.get_collections()
    finally:
        client.close()


def _check(ping: Callable[[str], None], address: str) -> StoreStatus:
    try:
        ping(address)
    except Exception:
        # Any failure means the same thing to the caller: this store cannot be used.
        return "down"
    return "ok"


@router.get("")
def get_health() -> Health:
    """The API process is running."""
    return Health()


@router.get("/ready", responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": Readiness}})
def get_readiness(
    settings: Annotated[Settings, Depends(get_settings)], response: Response
) -> Readiness:
    """The API can reach every store it needs."""
    result = Readiness(
        postgres=_check(_ping_postgres, settings.database_url),
        redis=_check(_ping_redis, settings.redis_url),
        qdrant=_check(_ping_qdrant, settings.qdrant_url),
    )
    if "down" in result.model_dump().values():
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
