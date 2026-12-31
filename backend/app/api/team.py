"""The people of a company, and the links that invite new ones."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, func, select

from app.api.auth import Email
from app.api.deps import (
    ManagerDep,
    OrgIdDep,
    Problem,
    RedisDep,
    Role,
    SessionDep,
    SettingsDep,
    slow_down,
)
from app.auth import limits
from app.auth.tokens import hash_token, make_secret_token
from app.db.models import Invite, User

router = APIRouter(prefix="/team", tags=["team"])

INVITE_LIFETIME = timedelta(days=7)


class Member(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    role: Role


class PendingInvite(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: Role
    expires_at: datetime


class NewInvite(BaseModel):
    email: Email
    role: Role


class InviteLink(BaseModel):
    link: str


@router.get("")
def list_members(session: SessionDep, org_id: OrgIdDep) -> list[Member]:
    members = session.scalars(select(User).where(User.org_id == org_id).order_by(User.id))
    return [Member.model_validate(member) for member in members]


@router.get("/invites", responses={status.HTTP_403_FORBIDDEN: {"model": Problem}})
def list_invites(session: SessionDep, manager: ManagerDep) -> list[PendingInvite]:
    """Invites that nobody has used yet. Their links cannot be shown again."""
    invites = session.scalars(
        select(Invite)
        .where(Invite.org_id == manager.org_id, Invite.expires_at > datetime.now(UTC))
        .order_by(Invite.id)
    )
    return [PendingInvite.model_validate(invite) for invite in invites]


@router.post(
    "/invites",
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_403_FORBIDDEN: {"model": Problem},
        status.HTTP_409_CONFLICT: {"model": Problem},
        status.HTTP_429_TOO_MANY_REQUESTS: {"model": Problem},
    },
)
def create_invite(
    session: SessionDep,
    settings: SettingsDep,
    redis: RedisDep,
    manager: ManagerDep,
    form: NewInvite,
) -> InviteLink:
    """Make a link for one person. A new invite for the same email replaces the old one."""
    slow_down(redis, limits.for_invites(manager.id))
    if session.scalar(select(User.id).where(func.lower(User.email) == form.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "This email already has an account.")
    token = make_secret_token()
    session.execute(
        delete(Invite).where(Invite.org_id == manager.org_id, Invite.email == form.email)
    )
    session.add(
        Invite(
            org_id=manager.org_id,
            email=form.email,
            role=form.role,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + INVITE_LIFETIME,
        )
    )
    session.commit()
    return InviteLink(link=f"{settings.app_url}/join#{token}")


@router.delete(
    "/invites/{invite_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={status.HTTP_403_FORBIDDEN: {"model": Problem}},
)
def cancel_invite(session: SessionDep, manager: ManagerDep, invite_id: uuid.UUID) -> None:
    session.execute(delete(Invite).where(Invite.id == invite_id, Invite.org_id == manager.org_id))
    session.commit()
