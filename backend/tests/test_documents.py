"""Uploading a newer document, reading it in the worker, and showing the result."""

import uuid
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from redis import ConnectionError as RedisConnectionError
from sqlalchemy.orm import Session

from app import jobs
from app.db.models import Document, Organization, Project, Section
from app.documents import read
from app.documents.read import read_document
from app.jobs import give_up_reading, read_document_job
from app.reading import SectionText, UnreadableFile
from tests.conftest import PDF, upload

SECTIONS = [
    SectionText(["3 During the meeting", "3.4 Topic timer"], 2, 3, ["The moderator shall warn."]),
    SectionText(["4 After the meeting"], 3, 3, ["The notes shall be sent."]),
]


@pytest.fixture
def document(client: TestClient, db: Session) -> Document:
    document = db.get(Document, uuid.UUID(upload(client).json()["document"]["id"]))
    assert document
    return document


def test_an_upload_is_sent_to_the_worker(client: TestClient, queue: list[str]) -> None:
    document = upload(client).json()["document"]

    assert queue == [document["id"]]


def test_reading_stores_the_sections_in_order(
    client: TestClient,
    db: Session,
    document: Document,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(read, "read_file", lambda path: (SECTIONS, [5]))

    read_document(db, document.id, tmp_path)
    read_document(db, document.id, tmp_path)  # the queue can deliver a job twice

    project = client.get(f"/api/v1/projects/{document.project_id}").json()
    assert project["document"]["status"] == "parsed"
    assert project["document"]["picture_pages"] == [5]
    sections = client.get(f"/api/v1/documents/{document.id}/sections").json()
    assert [section["text"] for section in sections] == [section.text for section in SECTIONS]
    assert sections[0]["heading_path"] == ["3 During the meeting", "3.4 Topic timer"]
    assert (sections[0]["page_start"], sections[0]["page_end"]) == (2, 3)


@pytest.mark.parametrize(
    ("problem", "shown"),
    [
        (UnreadableFile("This file is a scan."), "This file is a scan."),
        (RuntimeError("a bug in a library"), read.UNEXPECTED),
    ],
)
def test_a_failure_is_stored_with_words_for_the_person(
    db: Session,
    document: Document,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    problem: Exception,
    shown: str,
) -> None:
    def fail(path: Path) -> None:
        raise problem

    monkeypatch.setattr(read, "read_file", fail)

    read_document(db, document.id, tmp_path)

    assert (document.status, document.error) == ("failed", shown)


def test_a_disk_problem_is_left_for_the_queue_to_retry(
    db: Session, document: Document, tmp_path: Path
) -> None:
    (tmp_path / document.storage_key).unlink()

    with pytest.raises(FileNotFoundError):
        read_document(db, document.id, tmp_path)
    assert document.status == "parsing"


def test_the_screen_hears_about_it_when_every_retry_failed(
    db: Session, document: Document, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(jobs, "get_engine", db.get_bind)

    give_up_reading({"args": [str(document.id)]}, {"retries": 2, "max_retries": 2})

    db.refresh(document)
    assert (document.status, document.error) == ("failed", read.UNEXPECTED)


def test_an_upload_says_so_when_the_queue_is_down(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(document_id: str) -> None:
        raise RedisConnectionError

    monkeypatch.setattr(read_document_job, "send", fail)

    document = upload(client).json()["document"]

    assert document["status"] == "failed"
    assert document["error"] == "Reading could not start. Upload the file again."


def test_a_replaced_file_becomes_the_next_version(
    client: TestClient, db: Session, document: Document, queue: list[str]
) -> None:
    url = f"/api/v1/projects/{document.project_id}/documents"

    response = client.post(url, files={"file": (document.filename, PDF)})

    assert response.status_code == 202
    replacement = db.get(Document, uuid.UUID(response.json()["id"]))
    assert replacement
    assert (document.version, replacement.version) == (1, 2)
    project = client.get(f"/api/v1/projects/{document.project_id}").json()
    assert project["document"]["id"] == str(replacement.id)
    assert queue[-1] == str(replacement.id)


def test_a_bad_replacement_changes_nothing(client: TestClient, document: Document) -> None:
    url = f"/api/v1/projects/{document.project_id}/documents"

    response = client.post(url, files={"file": ("notes.txt", b"hello")})

    assert response.status_code == 400
    project = client.get(f"/api/v1/projects/{document.project_id}").json()
    assert project["document"]["id"] == str(document.id)


def test_another_organizations_document_stays_hidden(client: TestClient, db: Session) -> None:
    project = Project(
        organization=Organization(name="Other"),
        name="Secret",
        start_date=date(2027, 1, 1),
        deadline=date(2027, 1, 22),
    )
    document = Document(
        project=project, filename="srs.pdf", version=1, storage_key="x", sha256="a" * 64
    )
    db.add(Section(document=document, position=0, heading_path=[], text="Secret"))
    db.commit()

    sections = client.get(f"/api/v1/documents/{document.id}/sections")
    replace = client.post(
        f"/api/v1/projects/{project.id}/documents", files={"file": ("srs.pdf", PDF)}
    )

    assert (sections.status_code, replace.status_code) == (404, 404)
