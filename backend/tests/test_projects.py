import hashlib
import io
import zipfile
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Document, Organization, Project, User
from app.db.session import get_session
from app.main import app
from app.seed import seed
from app.settings import Settings, get_settings

PDF = b"%PDF-1.7 a small file for tests"


def make_docx() -> bytes:
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr("word/document.xml", "<document/>")
    return file.getvalue()


@pytest.fixture
def client(db: Session, tmp_path: Path) -> Iterator[TestClient]:
    seed(db)
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_settings] = lambda: Settings(upload_dir=tmp_path, max_upload_mb=1)
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def upload(
    client: TestClient, content: bytes = PDF, filename: str = "Vagai SRS.pdf", **fields: Any
) -> Response:
    data = {"name": "Vagai", "start_date": "2027-01-01", "deadline": "2027-01-22"} | fields
    return client.post("/api/v1/projects", data=data, files={"file": (filename, content)})


def test_upload_saves_the_project_and_the_exact_file(
    client: TestClient, db: Session, tmp_path: Path
) -> None:
    response = upload(client)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Vagai"
    assert body["start_date"] == "2027-01-01"
    assert body["deadline"] == "2027-01-22"
    assert body["document"]["filename"] == "Vagai SRS.pdf"
    assert body["document"]["status"] == "uploaded"

    document = db.scalars(select(Document)).one()
    assert (tmp_path / document.storage_key).read_bytes() == PDF
    assert document.sha256 == hashlib.sha256(PDF).hexdigest()


def test_a_word_file_is_accepted(client: TestClient) -> None:
    assert upload(client, make_docx(), "SRS.DOCX").status_code == 201


@pytest.mark.parametrize(
    ("filename", "content", "message"),
    [
        ("notes.txt", b"hello", "Choose a PDF or a Word file (.docx)."),
        ("", PDF, None),
        ("old.doc", b"\xd0\xcf\x11\xe0", "save it as .docx"),
        ("empty.pdf", b"", "This file is empty."),
        ("big.pdf", PDF + b"0" * 1024 * 1024, "too big. The limit is 1 MB."),
        ("renamed.pdf", b"hello", "not a working PDF file"),
        ("renamed.docx", b"hello", "not a working Word file"),
    ],
)
def test_a_file_we_cannot_use_is_rejected_and_nothing_is_saved(
    client: TestClient,
    db: Session,
    tmp_path: Path,
    filename: str,
    content: bytes,
    message: str | None,
) -> None:
    response = upload(client, content, filename)

    assert response.status_code in (400, 422)
    if message:
        assert message in response.json()["detail"]
    assert db.scalar(select(func.count()).select_from(Project)) == 0
    assert list(tmp_path.iterdir()) == []


def test_a_client_date_before_the_start_date_is_rejected(client: TestClient) -> None:
    response = upload(client, deadline="2026-12-31")

    assert response.status_code == 400
    assert response.json() == {"detail": "The client date must be after the start date."}


@pytest.mark.parametrize("name", ["", "   ", "a" * 201, "a\x00b"])
def test_a_project_needs_a_sensible_name(client: TestClient, name: str) -> None:
    assert upload(client, name=name).status_code == 422


def test_a_file_name_cannot_choose_the_folder(client: TestClient, tmp_path: Path) -> None:
    response = upload(client, filename="../../outside.pdf")

    assert response.json()["document"]["filename"] == "outside.pdf"
    assert len(list(tmp_path.iterdir())) == 1


def test_a_very_long_file_name_is_shortened_but_keeps_its_type(client: TestClient) -> None:
    filename = upload(client, filename="a" * 300 + ".pdf").json()["document"]["filename"]

    assert len(filename) == 255
    assert filename.endswith(".pdf")


def test_the_file_is_deleted_when_the_database_refuses_the_project(
    client: TestClient, db: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> None:
        raise RuntimeError("database is down")

    monkeypatch.setattr(db, "commit", fail)

    with pytest.raises(RuntimeError, match="database is down"):
        upload(client)
    assert list(tmp_path.iterdir()) == []


def test_projects_are_listed_newest_first(client: TestClient) -> None:
    upload(client, name="First")
    upload(client, name="Second")

    projects = client.get("/api/v1/projects").json()

    assert [project["name"] for project in projects] == ["Second", "First"]


def test_the_list_shows_the_newest_document(client: TestClient, db: Session) -> None:
    upload(client)
    project = db.scalars(select(Project)).one()
    db.add(
        Document(project=project, filename="new.pdf", version=1, storage_key="x", sha256="a" * 64)
    )
    db.commit()

    [listed] = client.get("/api/v1/projects").json()

    assert listed["document"]["filename"] == "new.pdf"


def test_another_organizations_projects_stay_hidden(client: TestClient, db: Session) -> None:
    other = Organization(name="Other")
    dates = {"start_date": date(2027, 1, 1), "deadline": date(2027, 1, 22)}
    db.add(Project(organization=other, name="Secret", **dates))
    db.commit()

    assert client.get("/api/v1/projects").json() == []


def test_seeding_twice_adds_one_account(db: Session) -> None:
    seed(db)
    seed(db)

    assert db.scalar(select(func.count()).select_from(User)) == 1
