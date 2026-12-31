"""Slow down guessing. Redis counts the tries, because it can forget them after some time."""

from dataclasses import dataclass

from redis import Redis

MINUTE = 60
HOUR = 60 * MINUTE
DAY = 24 * HOUR


@dataclass(frozen=True)
class Limit:
    key: str
    tries: int
    seconds: int


class TooManyTries(Exception):
    def __init__(self, wait_seconds: int) -> None:
        self.wait_seconds = wait_seconds


def count_try(redis: Redis, *limits: Limit) -> None:
    """Count first and check after, so many tries at the same moment cannot slip through."""
    with redis.pipeline() as pipe:
        for limit in limits:
            pipe.set(limit.key, 0, ex=limit.seconds, nx=True)
            pipe.incr(limit.key)
            pipe.ttl(limit.key)
        answers = pipe.execute()
    waits = [
        max(ttl, 1)
        for limit, tries, ttl in zip(limits, answers[1::3], answers[2::3], strict=True)
        if tries > limit.tries
    ]
    if waits:
        raise TooManyTries(max(waits))


def for_sign_in(email: str, ip: str) -> list[Limit]:
    return [
        # One person guessing one account.
        Limit(f"sign-in:{email}:{ip}", 5, 15 * MINUTE),
        # One person trying one common password on many accounts.
        Limit(f"sign-in-ip:{ip}", 100, 15 * MINUTE),
        # Many computers guessing one account. High, so a stranger cannot easily lock somebody out.
        Limit(f"sign-in-email:{email}", 100, DAY),
    ]


def forget_sign_in_tries(redis: Redis, email: str, ip: str) -> None:
    redis.delete(f"sign-in:{email}:{ip}", f"sign-in-email:{email}")


def for_sign_up(ip: str) -> list[Limit]:
    return [Limit(f"sign-up-ip:{ip}", 20, HOUR)]


def for_forgot_password(email: str, ip: str) -> list[Limit]:
    return [
        Limit(f"forgot:{email}:{ip}", 5, HOUR),
        Limit(f"forgot-ip:{ip}", 30, HOUR),
        Limit(f"forgot-email:{email}", 20, DAY),  # nobody's inbox should be flooded
    ]


def for_invites(user_id: object) -> list[Limit]:
    return [Limit(f"invite:{user_id}", 50, HOUR)]
