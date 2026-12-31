"""Check an uploaded file and save it. This knows nothing about HTTP or the database."""

import hashlib
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

MAX_NAME_LENGTH = 255  # the size of documents.filename


class RejectedFile(Exception):
    """The file cannot be used. The message is written for the person who chose it."""


@dataclass(frozen=True)
class StoredFile:
    storage_key: str
    sha256: str


def clean_filename(filename: str) -> str:
    """Keep the name for display only. It never decides where the file is saved."""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(character for character in name if character.isprintable()).strip()
    suffix = Path(name).suffix
    return name.removesuffix(suffix)[: MAX_NAME_LENGTH - len(suffix)] + suffix


def check_file(filename: str, file: BinaryIO, max_mb: int) -> None:
    suffix = Path(filename).suffix.lower()
    if suffix == ".doc":
        raise RejectedFile("This is an old Word file. Open it in Word and save it as .docx.")
    if suffix not in (".pdf", ".docx"):
        raise RejectedFile("Choose a PDF or a Word file (.docx).")

    size = file.seek(0, 2)
    if size == 0:
        raise RejectedFile("This file is empty.")
    if size > max_mb * 1024 * 1024:
        raise RejectedFile(f"This file is too big. The limit is {max_mb} MB.")

    # A name can lie, so look inside too.
    file.seek(0)
    looks_right = _is_pdf(file) if suffix == ".pdf" else _is_docx(file)
    if not looks_right:
        kind = "PDF" if suffix == ".pdf" else "Word"
        raise RejectedFile(f"This is not a working {kind} file. Try to open and save it again.")


def _is_pdf(file: BinaryIO) -> bool:
    # Some programs write a few bytes before the marker, and PDF readers accept that.
    return b"%PDF-" in file.read(1024)


def _is_docx(file: BinaryIO) -> bool:
    # A .docx file is a zip with the text in word/document.xml.
    try:
        with zipfile.ZipFile(file) as archive:
            return "word/document.xml" in archive.namelist()
    except zipfile.BadZipFile:
        return False


def save_file(file: BinaryIO, filename: str, upload_dir: Path) -> StoredFile:
    """Save under a random name, so two uploads never collide and no name can pick a folder."""
    storage_key = f"{uuid.uuid4()}{Path(filename).suffix.lower()}"
    path = upload_dir / storage_key
    upload_dir.mkdir(parents=True, exist_ok=True)

    digest = hashlib.sha256()
    file.seek(0)
    try:
        with path.open("xb") as target:
            while chunk := file.read(1024 * 1024):
                digest.update(chunk)
                target.write(chunk)
    except OSError:
        path.unlink(missing_ok=True)  # never leave half a file behind
        raise
    return StoredFile(storage_key, digest.hexdigest())
