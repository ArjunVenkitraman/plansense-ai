"""The two links with a secret inside: a new password, and an invite."""

import re
import smtplib
from datetime import UTC, datetime
from email.message import EmailMessage
from typing import Any, Self

import pytest
from fastapi.testclient import TestClient
from redis import ConnectionError as RedisConnectionError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth.reset import send_password_reset
from app.db.models import Invite, PasswordReset, User
from app.jobs import send_password_reset_job
from app.seed import DEVELOPER, LOCAL_PASSWORD, MANAGER
from app.settings import Settings
from tests.conftest import sign_in

NEW_PASSWORD = "rain on the window"


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch) -> list[EmailMessage]:
    messages: list[EmailMessage] = []

    class FakeServer:
        def __init__(self, *args: Any, **kwargs: Any) -> None: ...

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None: ...

        def send_message(self, message: EmailMessage) -> None:
            messages.append(message)

    monkeypatch.setattr(smtplib, "SMTP", FakeServer)
    return messages


def read_token(message: EmailMessage) -> str:
    match = re.search(r"http://localhost:5173/reset-password#(\S+)", message.get_content())
    assert match
    return match[1]


def reset(client: TestClient, token: str, password: str = NEW_PASSWORD) -> int:
    response = client.post(
        "/api/v1/auth/reset-password", json={"token": token, "password": password}
    )
    return response.status_code


# A new password


def test_forgot_password_never_says_whether_the_email_exists(
    visitor: TestClient, reset_queue: list[str]
) -> None:
    answers = [
        visitor.post("/api/v1/auth/forgot-password", json={"email": email})
        for email in (MANAGER, "nobody@example.com")
    ]

    assert [answer.status_code for answer in answers] == [202, 202]
    assert answers[0].content == answers[1].content
    assert reset_queue == [MANAGER, "nobody@example.com"]


def test_an_unknown_email_gets_no_message(
    visitor: TestClient, db: Session, settings: Settings, outbox: list[EmailMessage]
) -> None:
    send_password_reset(db, settings, "nobody@example.com")

    assert outbox == []


def test_the_link_sets_a_new_password_once(
    client: TestClient, db: Session, settings: Settings, outbox: list[EmailMessage]
) -> None:
    send_password_reset(db, settings, MANAGER)
    [message] = outbox
    token = read_token(message)
    assert message["To"] == MANAGER
    assert db.scalars(select(PasswordReset.token_hash)).one() != token
    assert reset(client, token, "short") == 400  # a mistake does not use up the link

    assert reset(client, token) == 204

    assert client.post("/api/v1/auth/refresh").status_code == 401  # signed out everywhere
    assert sign_in(client, MANAGER, LOCAL_PASSWORD).status_code == 401
    assert sign_in(client, MANAGER, NEW_PASSWORD).status_code == 200
    assert reset(client, token) == 400


def test_a_new_password_ends_the_wait_after_wrong_tries(
    visitor: TestClient, db: Session, settings: Settings, outbox: list[EmailMessage]
) -> None:
    for _ in range(6):
        sign_in(visitor, MANAGER, "a guess")
    send_password_reset(db, settings, MANAGER)

    reset(visitor, read_token(outbox[0]))

    assert sign_in(visitor, MANAGER, NEW_PASSWORD).status_code == 200


def test_only_the_newest_link_works(
    visitor: TestClient, db: Session, settings: Settings, outbox: list[EmailMessage]
) -> None:
    send_password_reset(db, settings, MANAGER)
    send_password_reset(db, settings, MANAGER)

    assert reset(visitor, read_token(outbox[0])) == 400
    assert reset(visitor, read_token(outbox[1])) == 204


def test_an_old_link_does_not_work(
    visitor: TestClient, db: Session, settings: Settings, outbox: list[EmailMessage]
) -> None:
    send_password_reset(db, settings, MANAGER)
    db.execute(update(PasswordReset).values(expires_at=datetime.now(UTC)))

    assert reset(visitor, read_token(outbox[0])) == 400


def test_one_inbox_cannot_be_flooded(visitor: TestClient, reset_queue: list[str]) -> None:
    answers = [
        visitor.post("/api/v1/auth/forgot-password", json={"email": MANAGER}).status_code
        for _ in range(6)
    ]

    assert answers == [202] * 5 + [429]
    assert len(reset_queue) == 5


def test_it_says_so_when_the_queue_is_down(
    visitor: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(email: str) -> None:
        raise RedisConnectionError

    monkeypatch.setattr(send_password_reset_job, "send", fail)

    response = visitor.post("/api/v1/auth/forgot-password", json={"email": MANAGER})

    assert response.status_code == 503


# An invite


def invite(client: TestClient, email: str = "Sana@example.com", role: str = "developer") -> str:
    response = client.post("/api/v1/team/invites", json={"email": email, "role": role})
    assert response.status_code == 201
    link: str = response.json()["link"]
    assert link.startswith("http://localhost:5173/join#")
    return link.partition("#")[2]


def join(client: TestClient, token: str, **extra: str) -> Any:
    body = {"token": token, "name": "Sana", "password": NEW_PASSWORD} | extra
    return client.post("/api/v1/auth/join", json=body)


def test_an_invited_person_joins_the_company_with_the_chosen_role(client: TestClient) -> None:
    token = invite(client)
    [pending] = client.get("/api/v1/team/invites").json()
    assert (pending["email"], pending["role"]) == ("sana@example.com", "developer")
    assert "link" not in pending
    client.cookies.clear()

    details = client.post("/api/v1/auth/invite", json={"token": token})
    assert details.json() == {"company": "Local", "email": "sana@example.com", "role": "developer"}
    # The person cannot choose another role or email.
    joined = join(client, token, role="manager", email="boss@example.com")

    assert joined.status_code == 201
    assert joined.json()["role"] == "developer"
    assert joined.json()["email"] == "sana@example.com"
    assert joined.json()["company"] == "Local"
    assert "Sana" in [person["name"] for person in client.get("/api/v1/team").json()]
    assert join(client, token).status_code == 400  # the link works once


def test_a_newer_invite_replaces_the_old_one(client: TestClient) -> None:
    first = invite(client)
    second = invite(client, role="tester")

    assert len(client.get("/api/v1/team/invites").json()) == 1
    assert join(client, first).status_code == 400
    assert join(client, second).json()["role"] == "tester"


def test_a_cancelled_invite_does_not_work(client: TestClient) -> None:
    token = invite(client)
    [pending] = client.get("/api/v1/team/invites").json()

    assert client.delete(f"/api/v1/team/invites/{pending['id']}").status_code == 204

    assert join(client, token).status_code == 400


def test_an_old_invite_does_not_work(client: TestClient, db: Session) -> None:
    token = invite(client)
    db.execute(update(Invite).values(expires_at=datetime.now(UTC)))

    assert join(client, token).status_code == 400
    assert client.get("/api/v1/team/invites").json() == []


def test_another_company_cannot_cancel_an_invite(client: TestClient, db: Session) -> None:
    token = invite(client)
    invite_id = db.scalars(select(Invite.id)).one()
    client.post(
        "/api/v1/auth/sign-up",
        json={
            "name": "Anita",
            "company": "Other",
            "email": "anita@example.com",
            "password": "coffee at the station",
        },
    )

    client.delete(f"/api/v1/team/invites/{invite_id}")

    assert client.post("/api/v1/auth/invite", json={"token": token}).status_code == 200


def test_a_person_with_an_account_cannot_be_invited(client: TestClient) -> None:
    response = client.post("/api/v1/team/invites", json={"email": DEVELOPER, "role": "tester"})

    assert response.status_code == 409


def test_an_invite_stays_when_its_email_got_an_account_in_the_meantime(
    client: TestClient, db: Session
) -> None:
    token = invite(client)
    manager = db.scalars(select(User).where(User.email == MANAGER)).one()
    db.add(
        User(
            org_id=manager.org_id,
            name="Sana",
            email="sana@example.com",
            role="tester",
            password_hash="!",
        )
    )
    db.commit()

    assert join(client, token).status_code == 409
