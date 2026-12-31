"""Read a saved document into sections and store them. The worker calls this."""

import logging
import uuid
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.db.models import Document, Section
from app.reading import UnreadableFile, read_file

logger = logging.getLogger(__name__)

UNEXPECTED = "Something went wrong while reading this file. Try to save it again, then upload it."


def read_document(session: Session, document_id: uuid.UUID, upload_dir: Path) -> None:
    document = session.get(Document, document_id)
    # The queue can deliver a job twice, so reading a finished document again must do nothing.
    if document is None or document.status in ("parsed", "failed"):
        return
    document.status = "parsing"
    session.commit()

    path = upload_dir / document.storage_key
    try:
        sections, picture_pages = read_file(path)
    except UnreadableFile as problem:
        return mark_failed(session, document_id, str(problem))
    except OSError:
        raise  # the disk may work again in a moment, so let the queue retry
    except Exception:
        # The same file would fail again, so do not retry. The log keeps the real cause.
        logger.exception("Reading document %s failed", document_id)
        return mark_failed(session, document_id, UNEXPECTED)

    # One transaction: the sections and the "parsed" status appear together or not at all.
    session.execute(delete(Section).where(Section.document_id == document_id))
    session.add_all(
        Section(
            document_id=document_id,
            position=position,
            heading_path=section.heading_path,
            page_start=section.page_start,
            page_end=section.page_end,
            text=section.text,
        )
        for position, section in enumerate(sections)
    )
    document.picture_pages = picture_pages
    document.status = "parsed"
    session.commit()


def mark_failed(session: Session, document_id: uuid.UUID, reason: str) -> None:
    document = session.get(Document, document_id)
    if document:
        document.status = "failed"
        document.error = reason
        session.commit()
