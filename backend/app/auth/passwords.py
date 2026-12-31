"""Passwords are never stored. Only a hash is, and a hash cannot be turned back."""

import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# NIST SP 800-63B: 15 characters when the password is the only thing that protects the account,
# and no rules such as "add a number", because people answer them with Password1!
MIN_LENGTH = 15
MAX_LENGTH = 128

# Argon2id with the OWASP minimum: 19 MiB of memory, 2 rounds, 1 thread. Being slow on purpose
# costs one person nothing, but makes guessing millions of passwords very expensive.
_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)

_KEYBOARD_ROWS = (
    "01234567890123456789",
    "abcdefghijklmnopqrstuvwxyz",
    "qwertyuiopasdfghjklzxcvbnm",
)


class WeakPassword(Exception):
    """The message tells the person what to change."""


def _normal(password: str) -> str:
    # The same letter can be typed in two ways, for example é as one character or as two.
    return unicodedata.normalize("NFKC", password)


def check_new_password(password: str, email: str) -> None:
    if len(password) < MIN_LENGTH:
        raise WeakPassword(
            f"Use {MIN_LENGTH} characters or more. A short sentence is easy to remember."
        )
    if len(password) > MAX_LENGTH:
        raise WeakPassword(f"Use {MAX_LENGTH} characters or fewer.")
    lowered = password.lower()
    if (
        len(set(lowered)) < 6
        or lowered == email.lower()
        or any(lowered in row for row in _KEYBOARD_ROWS)
    ):
        raise WeakPassword("This password is too easy to guess. Try a short sentence.")


def hash_password(password: str) -> str:
    return _hasher.hash(_normal(password))


# Checked when an email has no account, so that answer takes as long as a wrong password.
_NOBODY = hash_password("nobody has this password")


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _NOBODY, _normal(password))
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None
