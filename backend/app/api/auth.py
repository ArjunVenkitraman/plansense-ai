"""Creating an account, signing in and out, and setting a new password."""

import uuid
from datetime import UTC, datetime
from typing import Annotated

import dramatiq
from fastapi import APIRouter, Cookie, HTTPException, Request, Response, status
from pydantic import AfterValidator, BaseModel, EmailStr, Field, StringConstraints
from redis import RedisError
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import Problem, RedisDep, Role, SessionDep, SettingsDep, UserDep, slow_down
from app.auth import limits
from app.auth.passwords import WeakPassword, check_new_password, hash_password, verify_password
from app.auth.sessions import (
    IssuedSession,
    end_all_sessions,
    end_session,
    renew_session,
    start_session,
)
from app.auth.tokens import ACCESS_LIFETIME, hash_token, make_access_token
from app.db.models import Invite, Organization, PasswordReset, User
from app.jobs import send_password_reset_job
from app.settings import Settings

router = APIRouter(prefix="/auth", tags=["auth"])

ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"
REFRESH_PATH = "/api/v1/auth"  # the browser sends the refresh token nowhere else

Email = Annotated[EmailStr, AfterValidator(str.lower)]
Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\x00]*$"),
]
# check_new_password has the real rules. This only refuses huge texts early.
Password = Annotated[str, Field(max_length=1000)]
Token = Annotated[str, Field(max_length=200)]
RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE, include_in_schema=False)]


class SignUp(BaseModel):
    name: Name
    company: Name
    email: Email
    password: Password


class SignIn(BaseModel):
    email: Email
    password: Password


class ForgotPassword(BaseModel):
    email: Email


class NewPassword(BaseModel):
    token: Token
    password: Password


class InviteToken(BaseModel):
    token: Token


class Join(BaseModel):
    token: Token
    name: Name
    password: Password


class InviteDetails(BaseModel):
    company: str
    email: str
    role: Role


class Me(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    role: Role
    company: str


def _me(user: User) -> Me:
    return Me.model_validate(
        {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "company": user.organization.name,
        }
    )


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _set_cookies(response: Response, settings: Settings, issued: IssuedSession) -> None:
    """HttpOnly: scripts cannot read them. Secure: HTTPS only. Strict: not sent by other sites."""
    secure = settings.app_url.startswith("https://")
    response.set_cookie(
        ACCESS_COOKIE,
        make_access_token(issued.user.id, settings.jwt_secret.get_secret_value()),
        max_age=int(ACCESS_LIFETIME.total_seconds()),
        path="/api",
        httponly=True,
        secure=secure,
        samesite="strict",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        issued.refresh_token,
        expires=issued.expires_at,
        path=REFRESH_PATH,
        httponly=True,
        secure=secure,
        samesite="strict",
    )


def _hash_new_password(password: str, email: str) -> str:
    try:
        check_new_password(password, email)
    except WeakPassword as problem:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(problem)) from problem
    return hash_password(password)


def _add_user(session: Session, user: User) -> IssuedSession:
    """Save the account and sign it in."""
    session.add(user)
    try:
        session.flush()
    except IntegrityError as problem:
        # The database decides, so two requests at the same moment cannot both win.
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This email already has an account. Sign in instead."
        ) from problem
    issued = start_session(session, user)
    session.commit()
    return issued


@router.post(
    "/sign-up",
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": Problem},
        status.HTTP_409_CONFLICT: {"model": Problem},
        status.HTTP_429_TOO_MANY_REQUESTS: {"model": Problem},
    },
)
def sign_up(
    session: SessionDep,
    settings: SettingsDep,
    redis: RedisDep,
    request: Request,
    response: Response,
    form: SignUp,
) -> Me:
    """Create a company with its first member, a manager."""
    slow_down(redis, limits.for_sign_up(_ip(request)))
    user = User(
        organization=Organization(name=form.company),
        name=form.name,
        email=form.email,
        role="manager",
        password_hash=_hash_new_password(form.password, form.email),
    )
    issued = _add_user(session, user)
    _set_cookies(response, settings, issued)
    return _me(user)


@router.post(
    "/sign-in",
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": Problem},
        status.HTTP_429_TOO_MANY_REQUESTS: {"model": Problem},
    },
)
def sign_in(
    session: SessionDep,
    settings: SettingsDep,
    redis: RedisDep,
    request: Request,
    response: Response,
    form: SignIn,
) -> Me:
    slow_down(redis, limits.for_sign_in(form.email, _ip(request)))
    user = session.scalar(select(User).where(func.lower(User.email) == form.email))
    # An unknown email and a wrong password get the same answer, after the same amount of work.
    if not verify_password(form.password, user.password_hash if user else None) or user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is wrong.")
    limits.forget_sign_in_tries(redis, form.email, _ip(request))
    issued = start_session(session, user)
    session.commit()
    _set_cookies(response, settings, issued)
    return _me(user)


@router.get("/me", responses={status.HTTP_401_UNAUTHORIZED: {"model": Problem}})
def get_me(user: UserDep) -> Me:
    """Who is signed in. The page asks this first."""
    return _me(user)


@router.post(
    "/refresh",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={status.HTTP_401_UNAUTHORIZED: {"model": Problem}},
)
def refresh(
    session: SessionDep,
    settings: SettingsDep,
    response: Response,
    refresh_token: RefreshCookie = None,
) -> None:
    """Get a new access token without typing the password again."""
    issued = renew_session(session, refresh_token) if refresh_token else None
    session.commit()  # also when refused: a copied token has just ended its whole session
    if issued is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue.")
    _set_cookies(response, settings, issued)


@router.post("/sign-out", status_code=status.HTTP_204_NO_CONTENT)
def sign_out(session: SessionDep, response: Response, refresh_token: RefreshCookie = None) -> None:
    """End the session in the database too, so a copy of the cookie cannot renew it."""
    if refresh_token:
        end_session(session, refresh_token)
        session.commit()
    response.delete_cookie(ACCESS_COOKIE, path="/api", httponly=True, samesite="strict")
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH, httponly=True, samesite="strict")


@router.post(
    "/forgot-password",
    status_code=status.HTTP_202_ACCEPTED,
    responses={status.HTTP_429_TOO_MANY_REQUESTS: {"model": Problem}},
)
def forgot_password(redis: RedisDep, request: Request, form: ForgotPassword) -> None:
    """Always the same answer. The worker finds out whether the email has an account."""
    slow_down(redis, limits.for_forgot_password(form.email, _ip(request)))
    try:
        send_password_reset_job.send(form.email)
    except (RedisError, dramatiq.DramatiqError) as problem:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "The email could not be sent. Try again soon."
        ) from problem


@router.post(
    "/reset-password",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={status.HTTP_400_BAD_REQUEST: {"model": Problem}},
)
def reset_password(
    session: SessionDep, redis: RedisDep, request: Request, form: NewPassword
) -> None:
    """Use the link from the email. It works once, and signs out every device."""
    reset = session.scalar(
        select(PasswordReset)
        .where(
            PasswordReset.token_hash == hash_token(form.token),
            PasswordReset.expires_at > datetime.now(UTC),
        )
        .with_for_update()  # two requests at once must not both use the link
    )
    if reset is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "This link does not work any more. Ask for a new one."
        )
    user = session.get_one(User, reset.user_id)
    user.password_hash = _hash_new_password(form.password, user.email)
    session.delete(reset)
    end_all_sessions(session, user)
    session.commit()
    limits.forget_sign_in_tries(redis, user.email.lower(), _ip(request))


def _find_invite(session: Session, token: str) -> Invite:
    invite = session.scalar(
        select(Invite)
        .where(Invite.token_hash == hash_token(token), Invite.expires_at > datetime.now(UTC))
        .with_for_update()
    )
    if invite is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "This invite does not work any more. Ask your manager for a new link.",
        )
    return invite


@router.post("/invite", responses={status.HTTP_400_BAD_REQUEST: {"model": Problem}})
def open_invite(session: SessionDep, form: InviteToken) -> InviteDetails:
    """What the invite is for. A POST, because an address with a token would end up in logs."""
    invite = _find_invite(session, form.token)
    return InviteDetails.model_validate(
        {"company": invite.organization.name, "email": invite.email, "role": invite.role}
    )


@router.post(
    "/join",
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": Problem},
        status.HTTP_409_CONFLICT: {"model": Problem},
    },
)
def join(session: SessionDep, settings: SettingsDep, response: Response, form: Join) -> Me:
    """Create an account from an invite. The company, email and role come from the invite."""
    invite = _find_invite(session, form.token)
    user = User(
        org_id=invite.org_id,
        name=form.name,
        email=invite.email,
        role=invite.role,
        password_hash=_hash_new_password(form.password, invite.email),
    )
    session.execute(delete(Invite).where(Invite.id == invite.id))
    issued = _add_user(session, user)
    _set_cookies(response, settings, issued)
    return _me(user)
