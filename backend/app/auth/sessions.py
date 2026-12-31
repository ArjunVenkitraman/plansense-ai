"""Staying signed in: the refresh token behind the short access token.

Each refresh token works once and is then replaced. All tokens that follow from one sign in are a
"family". If a used token appears again, somebody has a copy, so the whole family is deleted and
that person has to sign in again.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.tokens import hash_token, make_secret_token
from app.db.models import RefreshToken, User

SESSION_LIFETIME = timedelta(days=30)
# Two browser tabs can renew at the same moment with the same token. That is not theft.
REUSE_GRACE = timedelta(seconds=10)


@dataclass
class IssuedSession:
    user: User
    refresh_token: str
    expires_at: datetime


def _issue(
    session: Session, user: User, family_id: uuid.UUID, expires_at: datetime
) -> IssuedSession:
    token = make_secret_token()
    session.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id,
            token_hash=hash_token(token),
            expires_at=expires_at,
        )
    )
    return IssuedSession(user, token, expires_at)


def start_session(session: Session, user: User) -> IssuedSession:
    now = datetime.now(UTC)
    session.execute(
        delete(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.expires_at < now)
    )
    return _issue(session, user, uuid.uuid4(), now + SESSION_LIFETIME)


def _lock_owner(session: Session, token_hash: str) -> User | None:
    """Renewing and signing out wait for each other, so a sign out is never overtaken."""
    return session.scalar(
        select(User)
        .join(RefreshToken, RefreshToken.user_id == User.id)
        .where(RefreshToken.token_hash == token_hash)
        .with_for_update(of=User)
    )


def renew_session(session: Session, token: str) -> IssuedSession | None:
    """Swap a refresh token for a new one. None means: sign in again."""
    now = datetime.now(UTC)
    token_hash = hash_token(token)
    user = _lock_owner(session, token_hash)
    current = session.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if user is None or current is None or current.expires_at <= now:
        return None
    if current.used_at and now - current.used_at > REUSE_GRACE:
        _delete_family(session, current.family_id)
        return None
    current.used_at = current.used_at or now
    # The end date stays the same, so even a busy session ends 30 days after signing in.
    return _issue(session, user, current.family_id, current.expires_at)


def end_session(session: Session, token: str) -> None:
    token_hash = hash_token(token)
    _lock_owner(session, token_hash)
    family_id = session.scalar(
        select(RefreshToken.family_id).where(RefreshToken.token_hash == token_hash)
    )
    if family_id:
        _delete_family(session, family_id)


def end_all_sessions(session: Session, user: User) -> None:
    session.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))


def _delete_family(session: Session, family_id: uuid.UUID) -> None:
    session.execute(delete(RefreshToken).where(RefreshToken.family_id == family_id))
