"""Turn a PDF or Word file into sections. No database and no HTTP here, so it is easy to test.

file -> lines and headings (pdf.py or word.py) -> sections (sections.py)
"""

from pathlib import Path

from app.reading import pdf, word
from app.reading.sections import SectionText, UnreadableFile, build_sections

__all__ = ["ReadResult", "SectionText", "UnreadableFile", "read_file"]

ReadResult = tuple[list[SectionText], list[int]]


def read_file(path: Path) -> ReadResult:
    """Return the sections, and the numbers of any PDF pages that hold only a picture."""
    if path.suffix == ".pdf":
        blocks, picture_pages = pdf.read_blocks(path)
    else:
        blocks, picture_pages = word.read_blocks(path), []

    sections = build_sections(blocks)
    if not sections:
        raise UnreadableFile("This file has no text.")
    return sections, picture_pages
