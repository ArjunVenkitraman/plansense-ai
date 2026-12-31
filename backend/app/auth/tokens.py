"""Two kinds of token.

The access token is a JWT: signed, readable, and valid for 15 minutes. It says who is asking.
Everything else (refresh, invite and reset) is a long random text. The database keeps only its
hash, so somebody who reads the database cannot use it.
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt

ACCESS_LIFETIME = timedelta(minutes=15)
ALGORITHM = "HS256"


def make_access_token(user_id: uuid.UUID, secret: str) -> str:
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "iat": now, "exp": now + ACCESS_LIFETIME}
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def read_access_token(token: str, secret: str) -> uuid.UUID | None:
    """The id of the person, or None when the token is expired, changed or not ours."""
    try:
        # The accepted algorithm is fixed here. Never trust the one written inside the token.
        claims = jwt.decode(
            token, secret, algorithms=[ALGORITHM], options={"require": ["sub", "exp"]}
        )
        return uuid.UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None


def make_secret_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """A fast hash is enough here. Unlike a password, 32 random bytes cannot be guessed."""
    return hashlib.sha256(token.encode()).hexdigest()
