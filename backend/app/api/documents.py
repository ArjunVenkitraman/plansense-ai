import uuid
from typing import Literal

import dramatiq
from fastapi import APIRouter, HTTPException, UploadFile, status
from pydantic import BaseModel, ConfigDict
from redis import RedisError
from sqlalchemy import func, select

from app.api.deps import ManagerDep, OrgIdDep, Problem, SessionDep, SettingsDep
from app.db.models import Document, Project, Section
from app.documents.read import mark_failed
from app.documents.upload import RejectedFile, check_file, clean_filename, save_file
from app.jobs import read_document_job

router = APIRouter(tags=["documents"])


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    status: Literal["uploaded", "parsing", "parsed", "failed"]
    error: str | None
    picture_pages: list[int]


class DocumentSection(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    heading_path: list[str]
    page_start: int | None
    page_end: int | None
    text: str


def add_document(
    session: SessionDep, settings: SettingsDep, project: Project, file: UploadFile
) -> Document:
    """Check the file, save it with its row, and ask the worker to read it."""
    filename = clean_filename(file.filename or "")
    try:
        check_file(filename, file.file, settings.max_upload_mb)
    except RejectedFile as problem:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(problem)) from problem

    stored = save_file(file.file, filename, settings.upload_dir)
    try:
        session.add(project)
        session.flush()
        last_version = session.scalar(
            select(func.max(Document.version)).where(
                Document.project_id == project.id, Document.filename == filename
            )
        )
        document = Document(
            project=project,
            filename=filename,
            version=(last_version or 0) + 1,
            storage_key=stored.storage_key,
            sha256=stored.sha256,
        )
        session.add(document)
        session.commit()
    except Exception:
        # Without its row, nothing would ever find this file again.
        (settings.upload_dir / stored.storage_key).unlink(missing_ok=True)
        raise

    # Only after the commit, or a fast worker would look for a row that is not there yet.
    try:
        read_document_job.send(str(document.id))
    except (RedisError, dramatiq.DramatiqError):
        mark_failed(session, document.id, "Reading could not start. Upload the file again.")
    return document


@router.post(
    "/projects/{project_id}/documents",
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": Problem},
        status.HTTP_403_FORBIDDEN: {"model": Problem},
        status.HTTP_404_NOT_FOUND: {"model": Problem},
    },
)
def replace_document(
    session: SessionDep,
    settings: SettingsDep,
    manager: ManagerDep,
    project_id: uuid.UUID,
    file: UploadFile,
) -> DocumentSummary:
    """Add a newer document. The old one stays, so nothing that points to it breaks."""
    project = session.scalar(
        select(Project)
        .where(Project.id == project_id, Project.org_id == manager.org_id)
        .with_for_update()  # two uploads at once must not get the same version number
    )
    if project is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This project does not exist.")
    return DocumentSummary.model_validate(add_document(session, settings, project, file))


@router.get(
    "/documents/{document_id}/sections",
    responses={status.HTTP_404_NOT_FOUND: {"model": Problem}},
)
def list_sections(
    session: SessionDep, org_id: OrgIdDep, document_id: uuid.UUID
) -> list[DocumentSection]:
    """The document as sections, in reading order. The list is empty until it has been read."""
    document = session.scalar(
        select(Document).join(Project).where(Document.id == document_id, Project.org_id == org_id)
    )
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This document does not exist.")
    sections = session.scalars(
        select(Section).where(Section.document_id == document_id).order_by(Section.position)
    )
    return [DocumentSection.model_validate(section) for section in sections]
