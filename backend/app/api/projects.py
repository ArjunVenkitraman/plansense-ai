import uuid
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on

from app.api.deps import OrgIdDep, Problem, SessionDep, SettingsDep
from app.db.models import Document, Project
from app.documents.upload import RejectedFile, check_file, clean_filename, save_file

router = APIRouter(prefix="/projects", tags=["projects"])

# PostgreSQL text cannot hold the character \x00.
ProjectName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00]*$"),
]


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    status: Literal["uploaded", "parsing", "parsed", "failed"]


class ProjectSummary(BaseModel):
    id: uuid.UUID
    name: str
    start_date: date
    deadline: date
    document: DocumentSummary | None


def _summary(project: Project, document: Document | None) -> ProjectSummary:
    return ProjectSummary(
        id=project.id,
        name=project.name,
        start_date=project.start_date,
        deadline=project.deadline,
        document=DocumentSummary.model_validate(document) if document else None,
    )


@router.get("")
def list_projects(session: SessionDep, org_id: OrgIdDep) -> list[ProjectSummary]:
    """Every project of the organization with its newest document, newest project first."""
    projects = session.scalars(
        select(Project).where(Project.org_id == org_id).order_by(Project.id.desc())
    ).all()
    # DISTINCT ON keeps the first row of each project, which is the newest document.
    newest = session.scalars(
        select(Document)
        .join(Project)
        .where(Project.org_id == org_id)
        .ext(distinct_on(Document.project_id))
        .order_by(Document.project_id, Document.id.desc())
    )
    documents = {document.project_id: document for document in newest}
    return [_summary(project, documents.get(project.id)) for project in projects]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_400_BAD_REQUEST: {"model": Problem}},
)
def create_project(
    session: SessionDep,
    settings: SettingsDep,
    org_id: OrgIdDep,
    name: Annotated[ProjectName, Form()],
    start_date: Annotated[date, Form()],
    deadline: Annotated[date, Form()],
    file: UploadFile,
) -> ProjectSummary:
    """Save a new project together with its requirements document.

    Both arrive in one request, so a rejected file never leaves an empty project behind.
    """
    if deadline < start_date:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "The client date must be after the start date."
        )
    filename = clean_filename(file.filename or "")
    try:
        check_file(filename, file.file, settings.max_upload_mb)
    except RejectedFile as problem:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(problem)) from problem

    stored = save_file(file.file, Path(filename).suffix, settings.upload_dir)
    project = Project(org_id=org_id, name=name, start_date=start_date, deadline=deadline)
    document = Document(
        project=project,
        filename=filename,
        version=1,
        storage_key=stored.storage_key,
        sha256=stored.sha256,
    )
    try:
        session.add_all([project, document])
        session.commit()
    except Exception:
        # Without its row, nothing would ever find this file again.
        (settings.upload_dir / stored.storage_key).unlink(missing_ok=True)
        raise
    return _summary(project, document)
