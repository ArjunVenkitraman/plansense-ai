"""Creating an account, signing in, staying signed in, and signing out."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import get_redis
from app.auth.passwords import WeakPassword, check_new_password, hash_password, verify_password
from app.auth.sessions import REUSE_GRACE
from app.db.models import Organization, RefreshToken, User
from app.main import app
from app.seed import DEVELOPER, LOCAL_PASSWORD, MANAGER, OLD_EMAIL, seed
from app.settings import LOCAL_JWT_SECRET, Settings
from tests.conftest import sign_in

PASSWORD = "tea in the morning"
SIGN_UP = {
    "name": "Meera",
    "company": "G2T",
    "email": "Meera@Example.com",
    "password": PASSWORD,
}


def me(client: TestClient) -> int:
    return client.get("/api/v1/auth/me").status_code


def refresh(client: TestClient, token: str | None = None) -> int:
    if token:
        client.cookies.set("refresh_token", token, path="/api/v1/auth")
    return client.post("/api/v1/auth/refresh").status_code


def refresh_cookie(client: TestClient) -> str:
    return next(
        cookie.value or "" for cookie in client.cookies.jar if cookie.name == "refresh_token"
    )


# Creating an account


def test_a_new_account_starts_a_company_and_is_signed_in(visitor: TestClient, db: Session) -> None:
    response = visitor.post("/api/v1/auth/sign-up", json=SIGN_UP)

    assert response.status_code == 201
    assert response.json() | {"id": None} == {
        "id": None,
        "name": "Meera",
        "email": "meera@example.com",
        "role": "manager",
        "company": "G2T",
    }
    assert me(visitor) == 200
    user = db.scalars(select(User).where(User.email == "meera@example.com")).one()
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash


def test_an_email_can_have_one_account(visitor: TestClient, db: Session) -> None:
    companies = db.scalar(select(func.count()).select_from(Organization))

    response = visitor.post("/api/v1/auth/sign-up", json=SIGN_UP | {"email": "MANAGER@example.com"})

    assert response.status_code == 409
    assert me(visitor) == 401
    assert db.scalar(select(func.count()).select_from(Organization)) == companies


@pytest.mark.parametrize(
    "change", [{"name": " "}, {"company": ""}, {"email": "meera"}, {"name": "a\x00b"}]
)
def test_an_account_needs_sensible_details(visitor: TestClient, change: dict[str, str]) -> None:
    assert visitor.post("/api/v1/auth/sign-up", json=SIGN_UP | change).status_code == 422


@pytest.mark.parametrize(
    ("password", "message"),
    [
        ("Password1!", "15 characters or more"),
        ("a" * 129, "128 characters or fewer"),
        ("abababababababab", "too easy"),
        ("123456789012345", "too easy"),
        ("qwertyuiopasdfgh", "too easy"),
        ("Meera@Example.com", "too easy"),
    ],
)
def test_a_weak_password_is_refused(password: str, message: str) -> None:
    with pytest.raises(WeakPassword, match=message):
        check_new_password(password, "meera@example.com")


def test_the_api_checks_a_new_password(visitor: TestClient) -> None:
    response = visitor.post("/api/v1/auth/sign-up", json=SIGN_UP | {"password": "short"})

    assert response.status_code == 400
    assert "15 characters" in response.json()["detail"]


def test_the_same_password_typed_on_another_keyboard_works() -> None:
    assert verify_password("cafe\u0301 at nine every day", hash_password("café at nine every day"))


# Signing in


def test_sign_in_sets_cookies_that_scripts_and_other_sites_cannot_use(visitor: TestClient) -> None:
    response = sign_in(visitor, "Manager@Example.com")

    assert response.status_code == 200
    assert response.json()["role"] == "manager"
    cookies = response.headers.get_list("set-cookie")
    assert len(cookies) == 2
    for cookie in cookies:
        assert "HttpOnly" in cookie
        assert "SameSite=strict" in cookie
        assert "Secure" not in cookie  # http://localhost
    assert "password" not in response.text


def test_cookies_need_https_on_a_real_server(visitor: TestClient, settings: Settings) -> None:
    settings.app_url = "https://plansense.example.com"

    cookies = sign_in(visitor, MANAGER).headers.get_list("set-cookie")

    assert all("Secure" in cookie for cookie in cookies)


def test_a_wrong_password_and_an_unknown_email_look_the_same(visitor: TestClient) -> None:
    wrong_password = sign_in(visitor, MANAGER, "not the password")
    unknown_email = sign_in(visitor, "nobody@example.com")

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert (
        wrong_password.json() == unknown_email.json() == {"detail": "Email or password is wrong."}
    )
    assert me(visitor) == 401


def test_guessing_is_stopped_after_five_tries(visitor: TestClient) -> None:
    for _ in range(5):
        assert sign_in(visitor, MANAGER, "a guess").status_code == 401

    blocked = sign_in(visitor, MANAGER)  # even the right password has to wait now

    assert blocked.status_code == 429
    assert blocked.json() == {"detail": "Too many tries. Wait 15 minutes, then try again."}
    assert 0 < int(blocked.headers["retry-after"]) <= 900
    assert sign_in(visitor, DEVELOPER).status_code == 200  # other people are not blocked


def test_signing_in_forgets_earlier_mistakes(visitor: TestClient) -> None:
    for _ in range(2):
        for _ in range(4):
            sign_in(visitor, MANAGER, "a guess")
        assert sign_in(visitor, MANAGER).status_code == 200


def test_sign_in_is_refused_when_tries_cannot_be_counted(visitor: TestClient) -> None:
    app.dependency_overrides[get_redis] = lambda: Redis.from_url("redis://127.0.0.1:1/0")

    assert sign_in(visitor, MANAGER).status_code == 503


# The access token


def make_token(user_id: object, secret: str = LOCAL_JWT_SECRET, minutes: int = 5) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=minutes)
    return jwt.encode({"sub": str(user_id), "exp": expires}, secret, algorithm="HS256")


def test_only_a_valid_token_is_accepted(visitor: TestClient, db: Session) -> None:
    user_id = db.scalars(select(User.id).where(User.email == MANAGER)).one()
    unsigned = jwt.encode({"sub": str(user_id), "exp": 9999999999}, "", algorithm="none")
    tokens = {
        make_token(user_id): 200,
        make_token(user_id, minutes=-1): 401,  # expired
        make_token(user_id, secret="a different secret of 32 characters"): 401,
        make_token(uuid.uuid4()): 401,  # a person who does not exist
        make_token("not an id"): 401,
        unsigned: 401,
        "nonsense": 401,
    }
    for token, status in tokens.items():
        visitor.cookies.set("access_token", token, path="/api")
        assert me(visitor) == status


# Staying signed in


def test_an_ended_access_token_is_renewed(client: TestClient) -> None:
    client.cookies.delete("access_token")
    assert me(client) == 401

    assert refresh(client) == 204
    assert me(client) == 200


def test_a_refresh_token_is_replaced_each_time(client: TestClient) -> None:
    first = refresh_cookie(client)

    refresh(client)

    assert refresh_cookie(client) != first


def test_two_tabs_can_renew_at_the_same_moment(client: TestClient) -> None:
    token = refresh_cookie(client)

    assert refresh(client, token) == 204
    assert refresh(client, token) == 204


def test_a_copied_refresh_token_ends_the_session(client: TestClient, db: Session) -> None:
    stolen = refresh_cookie(client)
    refresh(client)
    current = refresh_cookie(client)
    earlier = datetime.now(UTC) - REUSE_GRACE - timedelta(seconds=1)
    db.execute(
        update(RefreshToken).where(RefreshToken.used_at.is_not(None)).values(used_at=earlier)
    )

    client.cookies.clear()
    assert refresh(client, stolen) == 401
    client.cookies.clear()
    assert refresh(client, current) == 401


def test_a_session_ends_after_thirty_days(client: TestClient, db: Session) -> None:
    expires = db.scalars(select(RefreshToken.expires_at)).one()
    assert timedelta(days=29) < expires - datetime.now(UTC) <= timedelta(days=30)
    refresh(client)
    assert set(db.scalars(select(RefreshToken.expires_at))) == {expires}  # renewing adds no time

    db.execute(update(RefreshToken).values(expires_at=datetime.now(UTC)))

    assert refresh(client) == 401


def test_refreshing_needs_a_token(visitor: TestClient) -> None:
    assert refresh(visitor) == 401


def test_sign_out_ends_the_session_in_the_database(client: TestClient) -> None:
    token = refresh_cookie(client)

    assert client.post("/api/v1/auth/sign-out").status_code == 204

    assert me(client) == 401
    assert refresh(client, token) == 401


def test_signing_out_on_one_device_keeps_the_other(client: TestClient) -> None:
    laptop = refresh_cookie(client)
    client.cookies.clear()
    sign_in(client, MANAGER)

    client.post("/api/v1/auth/sign-out")

    assert refresh(client, laptop) == 204


# The local accounts


def test_seeding_twice_adds_each_account_once(db: Session) -> None:
    seed(db)
    seed(db)

    assert sorted(db.scalars(select(User.role))) == ["developer", "manager", "tester"]


def test_the_account_from_before_sign_in_keeps_its_company(db: Session) -> None:
    company = Organization(name="Local")
    db.add(User(organization=company, name="x", email=OLD_EMAIL, role="manager", password_hash="!"))

    seed(db)

    manager = db.scalars(select(User).where(User.email == MANAGER)).one()
    assert manager.organization is company
    assert verify_password(LOCAL_PASSWORD, manager.password_hash)


@pytest.mark.parametrize(
    "values",
    [
        {"app_url": "https://plansense.example.com"},
        {"app_url": "https://plansense.example.com", "jwt_secret": "short"},
        {"app_url": "http://plansense.example.com", "jwt_secret": "x" * 32},
    ],
)
def test_a_real_server_does_not_start_with_unsafe_settings(values: dict[str, str]) -> None:
    with pytest.raises(ValueError, match=r"JWT_SECRET|https"):
        Settings.model_validate(values)
