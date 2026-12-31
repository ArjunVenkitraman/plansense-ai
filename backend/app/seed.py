"""Add the one local account. Real sign in replaces it later.

compose.yaml runs this on every start, so it must be safe to run again:
    uv run python -m app.seed
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Organization, User
from app.db.session import get_engine

LOCAL_EMAIL = "local@example.com"


def find_local_user(session: Session) -> User | None:
    return session.scalar(select(User).where(func.lower(User.email) == LOCAL_EMAIL))


def seed(session: Session) -> None:
    if find_local_user(session):
        return
    # "!" is not a valid password hash, so nobody can sign in with this account.
    session.add(User(organization=Organization(name="Local"), email=LOCAL_EMAIL, password_hash="!"))
    session.commit()


if __name__ == "__main__":
    with Session(get_engine()) as session:
        seed(session)
