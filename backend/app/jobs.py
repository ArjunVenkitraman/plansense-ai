"""Slow work that runs in the worker and not in the API. Start the worker with:

    uv run dramatiq app.jobs --processes 1 --threads 2

The API calls `.send()`, which puts a message in Redis. The worker takes it from there.
"""

import uuid
from typing import Any

import dramatiq
from dramatiq.brokers.redis import RedisBroker
from sqlalchemy.orm import Session

from app.auth.reset import send_password_reset
from app.db.session import get_engine
from app.documents.read import UNEXPECTED, mark_failed, read_document
from app.settings import get_settings

dramatiq.set_broker(RedisBroker(url=get_settings().redis_url))  # type: ignore[no-untyped-call]

FIVE_MINUTES = 5 * 60 * 1000


@dramatiq.actor(max_retries=2, time_limit=FIVE_MINUTES, on_retry_exhausted="give_up_reading")
def read_document_job(document_id: str) -> None:
    with Session(get_engine()) as session:
        read_document(session, uuid.UUID(document_id), get_settings().upload_dir)


@dramatiq.actor
def give_up_reading(message: dict[str, Any], retries: dict[str, int]) -> None:
    """Every retry failed. Say so on the screen instead of showing "Reading" forever."""
    with Session(get_engine()) as session:
        mark_failed(session, uuid.UUID(message["args"][0]), UNEXPECTED)


@dramatiq.actor(max_retries=2, time_limit=60 * 1000)
def send_password_reset_job(email: str) -> None:
    with Session(get_engine()) as session:
        send_password_reset(session, get_settings(), email)
