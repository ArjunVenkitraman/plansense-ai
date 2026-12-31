"""These rules live in the database, so no code path can break them."""

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Document, Organization, Project, Section, User


def make_project(db: Session, **overrides: Any) -> Project:
    values: dict[str, Any] = {
        "name": "Vagai",
        "start_date": date(2027, 1, 1),
        "deadline": date(2027, 1, 22),
        "organization": Organization(name="G2T"),
    }
    project = Project(**(values | overrides))
    db.add(project)
    db.flush()
    return project


def make_document(db: Session, project: Project, **overrides: Any) -> Document:
    values: dict[str, Any] = {
        "filename": "srs.pdf",
        "version": 1,
        "storage_key": "uploads/srs.pdf",
        "sha256": "a" * 64,
    }
    document = Document(project=project, **(values | overrides))
    db.add(document)
    db.flush()
    return document


def make_section(db: Session, document: Document, **overrides: Any) -> Section:
    values: dict[str, Any] = {
        "position": 0,
        "heading_path": ["3 Features", "3.4 Topic timer"],
        "page_start": 11,
        "page_end": 12,
        "text": "The moderator shall warn the group when a topic runs over.",
    }
    section = Section(document=document, **(values | overrides))
    db.add(section)
    db.flush()
    return section


def test_a_new_project_gets_sensible_defaults(db: Session) -> None:
    project = make_project(db)
    db.refresh(project)

    assert project.id is not None
    assert project.productive_hours_per_day == Decimal("6")
    assert project.status == "active"
    assert project.created_at.tzinfo is not None


def test_a_deadline_before_the_start_date_is_rejected(db: Session) -> None:
    with pytest.raises(IntegrityError, match="deadline_not_before_start"):
        make_project(db, deadline=date(2026, 12, 31))


@pytest.mark.parametrize("hours", [0, 25])
def test_impossible_working_hours_are_rejected(db: Session, hours: int) -> None:
    with pytest.raises(IntegrityError, match="productive_hours_in_a_day"):
        make_project(db, productive_hours_per_day=hours)


def test_an_unknown_project_status_is_rejected(db: Session) -> None:
    with pytest.raises(IntegrityError, match="project_status"):
        make_project(db, status="nonsense")


def test_two_users_cannot_share_an_email_in_different_letter_case(db: Session) -> None:
    values = {"organization": Organization(name="G2T"), "role": "manager", "password_hash": "x"}
    db.add(User(name="Meera", email="pm@example.com", **values))
    db.flush()

    db.add(User(name="Meera", email="PM@Example.com", **values))
    with pytest.raises(IntegrityError, match="uq_users_email_lower"):
        db.flush()


def test_an_unknown_role_is_rejected(db: Session) -> None:
    organization = Organization(name="G2T")
    db.add(
        User(
            organization=organization,
            name="Meera",
            email="pm@example.com",
            role="boss",
            password_hash="x",
        )
    )
    with pytest.raises(IntegrityError, match="user_role"):
        db.flush()


def test_the_same_file_version_cannot_be_added_twice(db: Session) -> None:
    project = make_project(db)
    make_document(db, project)

    with pytest.raises(IntegrityError, match="uq_documents_project_id_filename_version"):
        make_document(db, project)


def test_a_project_can_hold_a_new_version_and_other_files(db: Session) -> None:
    project = make_project(db)
    make_document(db, project)
    make_document(db, project, version=2)
    make_document(db, project, filename="security.docx")

    assert db.scalar(select(func.count()).select_from(Document)) == 3


def test_an_unknown_document_status_is_rejected(db: Session) -> None:
    with pytest.raises(IntegrityError, match="document_status"):
        make_document(db, make_project(db), status="nonsense")


@pytest.mark.parametrize("values", [{"status": "failed"}, {"error": "Damaged"}])
def test_only_a_failed_document_has_an_error(db: Session, values: dict[str, str]) -> None:
    with pytest.raises(IntegrityError, match="failed_has_error"):
        make_document(db, make_project(db), **values)


def test_a_section_keeps_its_heading_path(db: Session) -> None:
    section = make_section(db, make_document(db, make_project(db)))
    db.refresh(section)

    assert section.heading_path == ["3 Features", "3.4 Topic timer"]


def test_a_section_from_a_word_file_can_have_no_pages(db: Session) -> None:
    section = make_section(db, make_document(db, make_project(db)), page_start=None, page_end=None)

    assert section.id is not None


@pytest.mark.parametrize(("start", "end"), [(0, 1), (12, 11), (11, None), (None, 11)])
def test_an_impossible_page_range_is_rejected(
    db: Session, start: int | None, end: int | None
) -> None:
    document = make_document(db, make_project(db))

    with pytest.raises(IntegrityError, match="valid_page_range"):
        make_section(db, document, page_start=start, page_end=end)


def test_deleting_a_project_deletes_its_documents_and_sections(db: Session) -> None:
    project = make_project(db)
    make_section(db, make_document(db, project))

    db.delete(project)
    db.flush()

    assert db.scalar(select(func.count()).select_from(Section)) == 0


def test_an_organization_with_projects_cannot_be_deleted(db: Session) -> None:
    project = make_project(db)

    db.delete(project.organization)
    with pytest.raises(IntegrityError, match="fk_projects_org_id_organizations"):
        db.flush()
