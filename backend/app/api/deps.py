"""What the API routes need from outside: settings, the database and the current organization."""

import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.seed import find_local_user
from app.settings import Settings, get_settings

SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[Session, Depends(get_session)]


class Problem(BaseModel):
    """An error with a message that the screen can show as it is."""

    detail: str


def get_current_org_id(session: SessionDep) -> uuid.UUID:
    """The organization of the person using the app.

    Every query filters on this. Sign in will change only this function.
    """
    user = find_local_user(session)
    if user is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The local account is missing. Run: python -m app.seed",
        )
    return user.org_id


OrgIdDep = Annotated[uuid.UUID, Depends(get_current_org_id)]
