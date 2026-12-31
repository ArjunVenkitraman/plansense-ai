"""Read a PDF. A PDF stores letters and their positions, not headings or paragraphs.

So this file works out the structure from what a reader sees: a heading is numbered, bigger or
bolder than the normal text. It uses rules and no AI, so the same file always gives the same result.
"""

import re
from collections import Counter
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.page import Page
from pdfplumber.utils.exceptions import PdfminerException

from app.reading.sections import NUMBERED, Block, UnreadableFile

MAX_PAGES = 300
MARGIN = 0.12  # headers and footers start this close to the top or bottom of a page
MAX_HEADING_LENGTH = 120

SYMBOL_WITHOUT_LETTER = re.compile(r"\(cid:\d+\)")  # usually a bullet from a symbol font
BULLET = re.compile(
    r"^([•●○▪■◦\uf0b7]|[-\u2013\u2212*]\s|\(?[a-zA-Z0-9]{1,3}[.)]\s|[A-Z]{2,}[-_ ]?\d+)"
)
CONTENTS_LINE = re.compile(r"(\.\s?){4,}\s*\w+$|^\d[\d.]*\s.*\s\d{1,3}$")
APPENDIX = re.compile(r"^(appendix|annex)\b", re.IGNORECASE)
SENTENCE_WORD = re.compile(r"\b(shall|must|will|should|is|are|can|may)\b", re.IGNORECASE)


@dataclass
class Line:
    text: str
    page: int
    top: float
    bottom: float
    left: float
    right: float
    size: float
    bold: bool
    in_margin: bool
    is_table: bool = False

    @property
    def style(self) -> tuple[float, bool]:
        return self.size, self.bold


def read_blocks(path: Path) -> tuple[list[Block], list[int]]:
    pages, picture_pages = _read_lines(path)
    if not any(pages):
        raise UnreadableFile(
            "This file is a scan: its pages are pictures, not text. "
            "Ask for the original PDF or Word file."
        )
    pages = _drop_contents_pages(_drop_headers_and_footers(pages))
    lines = [line for page in pages for line in page]
    levels = _find_headings(lines)
    return _join_lines(lines, levels), picture_pages


# --- letters to lines ---


def _read_lines(path: Path) -> tuple[list[list[Line]], list[int]]:
    pages: list[list[Line]] = []
    picture_pages: list[int] = []
    try:
        with pdfplumber.open(path) as pdf:
            if len(pdf.pages) > MAX_PAGES:
                raise UnreadableFile(
                    f"This file has {len(pdf.pages)} pages. The limit is {MAX_PAGES}."
                )
            for page in pdf.pages:
                lines = _page_lines(page)
                if not lines and page.images:
                    picture_pages.append(page.page_number)
                pages.append(lines)
                page.close()  # frees the memory of this page
    except PdfminerException as problem:
        if problem.args and isinstance(problem.args[0], PDFPasswordIncorrect):
            raise UnreadableFile(
                "This file is locked with a password. Save a copy without it."
            ) from problem
        raise UnreadableFile("This PDF is damaged and cannot be opened.") from problem
    return pages, picture_pages


def _page_lines(page: Page) -> list[Line]:
    tables = [table for table in page.find_tables() if _is_real_table(table)]

    def outside_tables(item: dict[str, Any]) -> bool:
        middle = (item["top"] + item["bottom"]) / 2
        return item["object_type"] != "char" or not any(
            box[0] <= item["x0"] <= box[2] and box[1] <= middle <= box[3]
            for box in (table.bbox for table in tables)
        )

    # Some PDFs draw each letter twice to look bold.
    text_page = page.filter(outside_tables).dedupe_chars()
    lines = [
        _to_line(found, page)
        # The space between words grows with the letters, so the tolerance must be relative.
        for found in text_page.extract_text_lines(x_tolerance_ratio=0.15)
    ]
    for table in tables:
        lines += _table_lines(table, page)
    return sorted((line for line in lines if line.text), key=lambda line: line.top)


def _to_line(found: dict[str, Any], page: Page) -> Line:
    letters = found["chars"]
    size = Counter(round(letter["size"] * 2) / 2 for letter in letters).most_common(1)[0][0]
    # LaTeX names its bold fonts CMBX.
    bold = [bool(re.search("bold|black|heavy|CMBX", c["fontname"], re.I)) for c in letters]
    top, bottom = found["top"], found["bottom"]
    return Line(
        text=_clean(found["text"]),
        page=page.page_number,
        top=top,
        bottom=bottom,
        left=found["x0"],
        right=found["x1"],
        size=size,
        bold=sum(bold) > len(bold) / 2,
        in_margin=top < page.height * MARGIN or bottom > page.height * (1 - MARGIN),
    )


def _clean(text: str) -> str:
    """Remove what PostgreSQL cannot store: the zero character and broken Unicode."""
    text = SYMBOL_WITHOUT_LETTER.sub("•", text).replace("\x00", "")
    return text.encode("utf-8", "ignore").decode("utf-8").strip()


def _is_real_table(table: Any) -> bool:
    """A box drawn around normal text is not a table."""
    return len(table.rows) >= 2 and max(len(row.cells) for row in table.rows) >= 2


def _table_lines(table: Any, page: Page) -> list[Line]:
    """One line for each row, so a requirement stays next to its ID and priority."""
    lines = []
    for row, cells in zip(table.rows, table.extract(x_tolerance_ratio=0.15), strict=True):
        words = [" ".join((cell or "").split()) for cell in cells]
        text = _clean(" | ".join(word for word in words if word))
        left, top, right, bottom = row.bbox
        lines.append(
            Line(
                text, page.page_number, top, bottom, left, right, 0, False,
                in_margin=False, is_table=True,
            )
        )  # fmt: skip
    return lines


# --- remove what is not part of the text ---


def _drop_headers_and_footers(pages: list[list[Line]]) -> list[list[Line]]:
    """Remove the lines that repeat at the edge of the pages, such as "Page 4 of 33"."""
    repeats = Counter(
        key
        for page in pages
        for key in {key for line in page if line.in_margin for key in _repeat_keys(line)}
    )

    def keep(line: Line) -> bool:
        if not line.in_margin:
            return True
        if re.fullmatch(r"\d+|[ivxlc]+", line.text):
            return False  # only a page number
        return max(repeats[key] for key in _repeat_keys(line)) < 3

    return [[line for line in page if keep(line)] for page in pages]


def _repeat_keys(line: Line) -> list[str]:
    """What stays the same when a header repeats: all of it, or all except the page number.

    "Page 4 of 33" on page 5 becomes "Page <-1> of 33", and so does "Page 5 of 33" on page 6.
    Headings that only look alike, such as "1. Part 1" and "2. Part 2", do not match.
    """
    keys = [line.text]
    for number in re.finditer(r"\d{1,4}", line.text):
        offset = f"<{int(number[0]) - line.page}>"
        keys.append(line.text[: number.start()] + offset + line.text[number.end() :])
    return keys


def _drop_contents_pages(pages: list[list[Line]]) -> list[list[Line]]:
    """Remove the table of contents, because it repeats every heading of the document."""
    result = []
    for page in pages:
        entries = [line for line in page if CONTENTS_LINE.search(line.text) and not line.is_table]
        is_contents_page = len(entries) >= 5 and len(entries) >= len(page) * 0.4
        result.append([line for line in page if line not in entries] if is_contents_page else page)
    return result


# --- headings ---


def _find_headings(lines: list[Line]) -> dict[int, int]:
    """Return the level of each line that is a heading, by its place in the list."""
    letters: Counter[tuple[float, bool]] = Counter()
    count: Counter[tuple[float, bool]] = Counter()
    right_edge: dict[int, float] = {}
    for line in lines:
        right_edge[line.page] = max(right_edge.get(line.page, 0), line.right)
        if not line.is_table:
            letters[line.style] += len(line.text)
            count[line.style] += 1
    if not letters:
        return {}
    # A style with many long lines is normal text, even if it is big or bold.
    common = {letters.most_common(1)[0][0]} | {
        style
        for style, total in letters.items()
        if total > letters.total() * 0.15 and total / count[style] > 40
    }
    body_size = max(size for size, _ in common)

    numbered: dict[int, int] = {}
    unnumbered: list[int] = []
    for index, line in enumerate(lines):
        if line.is_table or (line.style in common and line.bold):
            continue
        bigger = line.size > body_size * 1.08
        # "ID: 12 Priority: 3" in bold is a form, not a title.
        bolder = line.bold and line.size >= body_size * 0.95 and line.text.count(":") < 2
        # The first line of a paragraph reaches the right edge. A title stops before it.
        stops_early = line.right < right_edge[line.page] * 0.85

        match = NUMBERED.match(line.text)
        if match and match[2][0].isalpha() and len(line.text) <= MAX_HEADING_LENGTH:
            parts = match[1].count(".") + 1
            plain_title = parts > 1 and stops_early and _looks_like_a_title(match[2])
            if bigger or bolder or plain_title:
                numbered[index] = parts
        elif (bigger or (bolder and stops_early)) and _looks_like_a_title(line.text):
            unnumbered.append(index)

    # In a numbered document, big text before "1 Introduction" is the title page.
    if len(numbered) >= 3:
        first = min(numbered)
        unnumbered = [index for index in unnumbered if index > first]
    return numbered | _levels_from_size(lines, numbered, unnumbered)


def _looks_like_a_title(text: str) -> bool:
    """Tell "3.1 User accounts" from "3.1 The user shall sign in", when both look the same."""
    return (
        text[0].isalpha()
        and text[-1] not in ".:;,"
        and len(text.split()) <= 12
        and not SENTENCE_WORD.search(text)
    )


def _levels_from_size(
    lines: list[Line], numbered: dict[int, int], unnumbered: list[int]
) -> dict[int, int]:
    """Give a heading without a number the level of the numbered headings of its size."""
    seen: dict[float, Counter[int]] = {}
    for index, level in numbered.items():
        seen.setdefault(lines[index].size, Counter())[level] += 1
    level_of = {size: counts.most_common(1)[0][0] for size, counts in seen.items()}

    # A new size goes one level below the headings that are bigger.
    for size in sorted({lines[index].size for index in unnumbered}, reverse=True):
        if size not in level_of:
            bigger = [level for other, level in level_of.items() if other > size]
            level_of[size] = max(bigger, default=0) + 1

    levels: dict[int, int] = {}
    last_number: int | None = None
    for index in sorted([*numbered, *unnumbered]):
        line = lines[index]
        if index in numbered:
            last_number = index
        elif APPENDIX.match(line.text):
            levels[index] = 1
        elif last_number is not None and line.size <= lines[last_number].size:
            # Only bigger text starts a new part. This belongs to the numbered heading above it.
            levels[index] = max(level_of[line.size], numbered[last_number] + 1)
        else:
            levels[index] = level_of[line.size]
    return levels


# --- lines to paragraphs ---


def _join_lines(lines: list[Line], levels: dict[int, int]) -> list[Block]:
    """A long sentence fills several lines. Join them, so it can be found and quoted later."""
    gaps = Counter(
        round(line.top - before.top)
        for before, line in pairwise(lines)
        if line.page == before.page and line.top > before.top and not line.is_table
    )
    line_height = gaps.most_common(1)[0][0] if gaps else 0

    blocks: list[Block] = []
    before: Line | None = None
    for index, line in enumerate(lines):
        level = levels.get(index)
        last = blocks[-1] if blocks else None
        if last and before and _continues(before, line, last, level, line_height):
            joiner = "" if last.text.endswith("-") else " "
            last.text += joiner + line.text
        else:
            blocks.append(Block(line.text, line.page, level))
        before = line
    return blocks


def _continues(
    before: Line, line: Line, last: Block, level: int | None, line_height: float
) -> bool:
    if line.is_table or before.is_table or BULLET.match(line.text) or NUMBERED.match(line.text):
        return False
    if line.page != before.page:
        # A sentence that runs over the page edge. Its block keeps the page where it starts.
        return level is None and last.level is None and line.text[0].islower()
    if last.level is not None:
        # The second line of a long heading looks exactly like the first.
        close = line.top - before.bottom < before.size
        return level is not None and line.style == before.style and close
    return level is None and line.top - before.top <= max(line_height, line.size) * 1.35
