"""The database tables. PostgreSQL is the source of truth for everything the app knows.

After changing a model, create a migration:
    uv run alembic revision --autogenerate -m "what changed"
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    # Fixed names let a later migration find and change a constraint.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Record(Base):
    """Columns that every table has."""

    __abstract__ = True

    # UUIDv7 starts with the time, so new rows land together in the index.
    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("uuidv7()"), sort_order=-1
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), sort_order=99
    )


class Organization(Record):
    """One company. No organization can see another one's data."""

    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(200))


class User(Record):
    __tablename__ = "users"
    __table_args__ = (
        # lower() stops PM@x.com and pm@x.com from becoming two accounts.
        Index("uq_users_email_lower", func.lower(text("email")), unique=True),
        CheckConstraint("role IN ('manager', 'developer', 'tester')", name="user_role"),
    )

    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(320))
    role: Mapped[str] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(255))

    organization: Mapped[Organization] = relationship()


class RefreshToken(Record):
    """Keeps one browser signed in. app/auth/sessions.py explains the rules."""

    __tablename__ = "refresh_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PasswordReset(Record):
    """A "forgot password" link. The row is deleted when the link is used."""

    __tablename__ = "password_resets"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Invite(Record):
    """An invitation to join a company. The row is deleted when the person joins."""

    __tablename__ = "invites"
    __table_args__ = (
        UniqueConstraint("org_id", "email"),
        CheckConstraint("role IN ('manager', 'developer', 'tester')", name="invite_role"),
    )

    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    email: Mapped[str] = mapped_column(String(320))
    role: Mapped[str] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    organization: Mapped[Organization] = relationship()


class Project(Record):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("deadline >= start_date", name="deadline_not_before_start"),
        CheckConstraint(
            "productive_hours_per_day > 0 AND productive_hours_per_day <= 24",
            name="productive_hours_in_a_day",
        ),
        CheckConstraint("status IN ('active', 'archived')", name="project_status"),
    )

    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    start_date: Mapped[date]
    deadline: Mapped[date]
    productive_hours_per_day: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), server_default=text("6")
    )
    status: Mapped[str] = mapped_column(String(20), server_default="active")

    organization: Mapped[Organization] = relationship()


class Document(Record):
    """One uploaded file. Replacing a file adds a new version and keeps the old one."""

    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("project_id", "filename", "version"),
        CheckConstraint(
            "status IN ('uploaded', 'parsing', 'parsed', 'failed')", name="document_status"
        ),
        # A failure without a reason would leave the person guessing.
        CheckConstraint("(status = 'failed') = (error IS NOT NULL)", name="failed_has_error"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(String(255))
    version: Mapped[int]
    storage_key: Mapped[str] = mapped_column(String(500))
    sha256: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), server_default="uploaded")
    error: Mapped[str | None] = mapped_column(Text)
    # Pages that hold only a picture, so the person knows what was not read.
    picture_pages: Mapped[list[int]] = mapped_column(ARRAY(Integer), server_default="{}")

    project: Mapped[Project] = relationship()


class Section(Record):
    """One part of a parsed document. Every task will point back to the section behind it."""

    __tablename__ = "sections"
    __table_args__ = (
        UniqueConstraint("document_id", "position"),
        # Word files have no fixed pages, so both can be empty, but never only one.
        CheckConstraint(
            "(page_start IS NULL AND page_end IS NULL) OR "
            "(page_start IS NOT NULL AND page_end IS NOT NULL "
            "AND page_start >= 1 AND page_end >= page_start)",
            name="valid_page_range",
        ),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    position: Mapped[int]
    heading_path: Mapped[list[str]] = mapped_column(ARRAY(Text))
    page_start: Mapped[int | None]
    page_end: Mapped[int | None]
    text: Mapped[str] = mapped_column(Text)

    document: Mapped[Document] = relationship()
