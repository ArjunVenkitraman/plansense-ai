"""What the API routes need from outside: settings, the stores and the person who is asking."""

import uuid
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import Cookie, Depends, HTTPException, Request, status
from pydantic import BaseModel
from redis import Redis, RedisError
from sqlalchemy.orm import Session

from app.auth.limits import Limit, TooManyTries, count_try
from app.auth.tokens import read_access_token
from app.db.models import User
from app.db.session import get_session
from app.settings import Settings, get_settings

SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[Session, Depends(get_session)]

Role = Literal["manager", "developer", "tester"]


class Problem(BaseModel):
    """An error with a message that the screen can show as it is."""

    detail: str


@lru_cache
def _redis(url: str) -> Redis:
    return Redis.from_url(url, socket_connect_timeout=2, socket_timeout=2)


def get_redis(settings: SettingsDep) -> Redis:
    return _redis(settings.redis_url)


RedisDep = Annotated[Redis, Depends(get_redis)]


def slow_down(redis: Redis, limits: list[Limit]) -> None:
    """Count this try, and refuse it when there were too many."""
    try:
        count_try(redis, *limits)
    except TooManyTries as problem:
        minutes = -(-problem.wait_seconds // 60)  # rounded up
        wait = "1 minute" if minutes == 1 else f"{minutes} minutes"
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Too many tries. Wait {wait}, then try again.",
            headers={"Retry-After": str(problem.wait_seconds)},
        ) from problem
    except RedisError as problem:
        # Without the counter nothing would stop guessing, so refuse instead of letting it pass.
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "This does not work right now. Try again soon."
        ) from problem


def refuse_other_websites(request: Request) -> None:
    """Another website must not press buttons here with your cookies (CSRF).

    Browsers say in this header where a request comes from, and a website cannot change it.
    """
    changes_something = request.method not in ("GET", "HEAD", "OPTIONS")
    if changes_something and request.headers.get("sec-fetch-site") in ("cross-site", "same-site"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This request came from another website.")


def get_current_user(
    session: SessionDep,
    settings: SettingsDep,
    access_token: Annotated[str | None, Cookie(include_in_schema=False)] = None,
) -> User:
    """Authentication: who is asking?

    The token only says who. The role and the company come from the database on every request, so
    a change there counts at once and not when the token ends.
    """
    user_id = access_token and read_access_token(
        access_token, settings.jwt_secret.get_secret_value()
    )
    user = session.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue.")
    return user


UserDep = Annotated[User, Depends(get_current_user)]


def get_current_org_id(user: UserDep) -> uuid.UUID:
    """The company of the person who is asking. Every query filters on this."""
    return user.org_id


OrgIdDep = Annotated[uuid.UUID, Depends(get_current_org_id)]


def get_manager(user: UserDep) -> User:
    """Authorization: may this person do it?"""
    if user.role != "manager":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a manager can do this.")
    return user


ManagerDep = Annotated[User, Depends(get_manager)]
