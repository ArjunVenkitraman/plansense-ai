"""The "forgot password" email. The worker runs this, not the API.

The API only passes the email address on. So its answer takes the same time whether the address
has an account or not, and nobody can find out by measuring.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.auth.tokens import hash_token, make_secret_token
from app.db.models import PasswordReset, User
from app.mail import send_mail
from app.settings import Settings

RESET_LIFETIME = timedelta(minutes=30)


def send_password_reset(session: Session, settings: Settings, email: str) -> None:
    user = session.scalar(
        select(User).where(func.lower(User.email) == email.lower()).with_for_update()
    )
    if user is None:
        return
    token = make_secret_token()
    # Only the newest link works.
    session.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    session.add(
        PasswordReset(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + RESET_LIFETIME,
        )
    )
    session.commit()
    # A browser never sends the part after # to a server, so the token stays out of server logs.
    link = f"{settings.app_url}/reset-password#{token}"
    send_mail(
        settings,
        to=user.email,
        subject="Set a new PlanSense password",
        body=(
            f"Hello {user.name},\n\n"
            f"Open this link to set a new password:\n{link}\n\n"
            "It works once, for 30 minutes. If you did not ask for it, ignore this email. "
            "Your password has not changed.\n"
        ),
    )
