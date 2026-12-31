"""Read a Word file. Word marks its headings, so this is easier than a PDF.

It reads the XML of the file directly. The helpers of python-docx skip text that was added with
"Track changes" or sits in a form field, and a skipped sentence would be a lost requirement.
"""

import re
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.oxml.ns import qn
from lxml.etree import XMLSyntaxError

from app.reading.sections import NUMBERED, Block, UnreadableFile

MAX_UNPACKED_BYTES = 300 * 1024 * 1024
MARKUP = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
# Deleted text, and the second copy that Word keeps of each text box for old programs.
SKIPPED = {qn("w:del"), qn("w:moveFrom"), f"{MARKUP}Fallback"}


def read_blocks(path: Path) -> list[Block]:
    try:
        with zipfile.ZipFile(path) as archive:
            # A tiny zip can unpack to many gigabytes and fill the memory.
            if sum(item.file_size for item in archive.infolist()) > MAX_UNPACKED_BYTES:
                raise UnreadableFile("This Word file is too big to read.")
        document = Document(str(path))
    except (zipfile.BadZipFile, PackageNotFoundError, KeyError, ValueError, XMLSyntaxError) as e:
        raise UnreadableFile("This Word file is damaged and cannot be opened.") from e

    styles = _Styles(document.styles.element)
    numbers = _HeadingNumbers()
    blocks: list[Block] = []
    for element in _paragraphs_and_tables(document.element.body):
        if element.tag == qn("w:tbl"):
            blocks += [Block(row) for row in _table_rows(element)]
            continue
        text = _text(element)
        if not any(letter.isalnum() for letter in text) or styles.is_contents(element):
            continue
        level = styles.heading_level(element)
        if level is None:
            is_list_item = styles.is_numbered(element) and not re.match(r"[•\-\d]", text)
            blocks.append(Block(f"• {text}" if is_list_item else text))
        else:
            # Word draws automatic numbers on the screen, but does not store them in the text.
            if styles.is_numbered(element) and not NUMBERED.match(text):
                text = f"{numbers.next(level)} {text}"
            blocks.append(Block(text, level=level))
    return blocks


def _paragraphs_and_tables(parent: Any) -> Iterator[Any]:
    for child in parent:
        if child.tag in (qn("w:p"), qn("w:tbl")):
            yield child
        elif child.tag not in SKIPPED:
            yield from _paragraphs_and_tables(child)  # look inside form fields and similar boxes


def _text(element: Any) -> str:
    parts: list[str] = []

    def collect(node: Any) -> None:
        for child in node:
            if child.tag in SKIPPED:
                continue
            if child.tag == qn("w:t"):
                parts.append(child.text or "")
            elif child.tag in (qn("w:tab"), qn("w:br"), qn("w:cr")):
                parts.append(" ")
            elif child.tag == qn("w:noBreakHyphen"):
                parts.append("-")
            else:
                collect(child)
                if child.tag == qn("w:p"):
                    parts.append(" ")

    collect(element)
    return " ".join("".join(parts).split())


def _table_rows(table: Any) -> Iterator[str]:
    """One line for each row, so a requirement stays next to its ID and priority."""
    for row in table.iter(qn("w:tr")):
        if next(row.iterancestors(qn("w:tbl"))) is not table:
            continue  # a row of a table inside this table. Its text is part of the outer cell
        cells = [_text(cell) for cell in row.iter(qn("w:tc"))
                 if next(cell.iterancestors(qn("w:tr"))) is row]  # fmt: skip
        if text := " | ".join(cell for cell in cells if cell):
            yield text


class _Styles:
    """Answers questions about a paragraph. A style can take its settings from a parent style."""

    def __init__(self, element: Any) -> None:
        self._by_id = {style.get(qn("w:styleId")): style for style in element.iter(qn("w:style"))}

    def _chain(self, paragraph: Any) -> Iterator[Any]:
        """The paragraph itself, then its style, then the parent of that style."""
        yield paragraph
        reference = paragraph.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
        seen = set()
        while reference is not None and (style_id := reference.get(qn("w:val"))) not in seen:
            seen.add(style_id)
            style = self._by_id.get(style_id)
            if style is None:
                return
            yield style
            reference = style.find(qn("w:basedOn"))

    def _names(self, paragraph: Any) -> list[str]:
        styles = list(self._chain(paragraph))[1:]
        names = [style.find(qn("w:name")) for style in styles]
        return [name.get(qn("w:val"), "").lower() for name in names if name is not None]

    def is_contents(self, paragraph: Any) -> bool:
        return any(re.match(r"toc \d", name) for name in self._names(paragraph))

    def heading_level(self, paragraph: Any) -> int | None:
        for item in self._chain(paragraph):
            outline = item.find(f"{qn('w:pPr')}/{qn('w:outlineLvl')}")
            if outline is not None:
                level = int(outline.get(qn("w:val"), "9")) + 1
                return level if level <= 9 else None  # Word uses 9 for normal text
        for name in self._names(paragraph):
            if match := re.fullmatch(r"heading (\d)", name):
                return int(match[1])
        return None

    def is_numbered(self, paragraph: Any) -> bool:
        for item in self._chain(paragraph):
            number = item.find(f"{qn('w:pPr')}/{qn('w:numPr')}/{qn('w:numId')}")
            if number is not None:
                return bool(number.get(qn("w:val")) != "0")  # 0 turns numbering off
        return False


class _HeadingNumbers:
    """Count headings the way Word does: 1, 1.1, 1.2, 2, 2.1."""

    def __init__(self) -> None:
        self._counts = [0] * 9

    def next(self, level: int) -> str:
        self._counts[level - 1] += 1
        self._counts[level:] = [0] * (9 - level)
        return ".".join(str(max(count, 1)) for count in self._counts[:level])
