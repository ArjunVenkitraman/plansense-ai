import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on

from app.api.deps import ManagerDep, OrgIdDep, Problem, SessionDep, SettingsDep
from app.api.documents import DocumentSummary, add_document
from app.db.models import Document, Project

router = APIRouter(prefix="/projects", tags=["projects"])

# PostgreSQL text cannot hold the character \x00.
ProjectName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00]*$"),
]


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


@router.get("/{project_id}", responses={status.HTTP_404_NOT_FOUND: {"model": Problem}})
def get_project(session: SessionDep, org_id: OrgIdDep, project_id: uuid.UUID) -> ProjectSummary:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.org_id == org_id)
    )
    if project is None:
        # Also for a project of another organization: do not reveal that it exists.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This project does not exist.")
    newest = session.scalar(
        select(Document)
        .where(Document.project_id == project_id)
        .order_by(Document.id.desc())
        .limit(1)
    )
    return _summary(project, newest)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": Problem},
        status.HTTP_403_FORBIDDEN: {"model": Problem},
    },
)
def create_project(
    session: SessionDep,
    settings: SettingsDep,
    manager: ManagerDep,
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
    project = Project(org_id=manager.org_id, name=name, start_date=start_date, deadline=deadline)
    document = add_document(session, settings, project, file)
    return _summary(project, document)
