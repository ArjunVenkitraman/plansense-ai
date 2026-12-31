"""Add three accounts to try the app with, one for each role. Only on your own computer.

compose.yaml runs this on every start, so it must be safe to run again:
    uv run python -m app.seed
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.db.models import Organization, User
from app.db.session import get_engine
from app.settings import get_settings

LOCAL_PASSWORD = "plansense-local"
MANAGER = "manager@example.com"
DEVELOPER = "developer@example.com"
TESTER = "tester@example.com"
# Before sign in existed, every project belonged to the company of this account.
OLD_EMAIL = "local@example.com"


def _find(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(func.lower(User.email) == email))


def _add(session: Session, organization: Organization, email: str, role: str) -> User:
    user = User(
        organization=organization,
        name=f"Local {role}",
        email=email,
        role=role,
        password_hash=hash_password(LOCAL_PASSWORD),
    )
    session.add(user)
    return user


def seed(session: Session) -> None:
    manager = _find(session, MANAGER)
    if manager is None:
        old = _find(session, OLD_EMAIL)
        if old:  # keep its company, so projects from before are still there
            old.name, old.email = "Local manager", MANAGER
            old.password_hash = hash_password(LOCAL_PASSWORD)
            manager = old
        else:
            manager = _add(session, Organization(name="Local"), MANAGER, "manager")
    for email, role in ((DEVELOPER, "developer"), (TESTER, "tester")):
        if _find(session, email) is None:
            _add(session, manager.organization, email, role)
    session.commit()


if __name__ == "__main__":
    # Everybody can read this password in the repository, so it must never reach a real server.
    if get_settings().is_local:
        with Session(get_engine()) as session:
            seed(session)
