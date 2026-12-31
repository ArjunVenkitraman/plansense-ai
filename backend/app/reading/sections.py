"""Group blocks of text under their headings."""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

# "3.4 Topic timer" gives "3.4" and "Topic timer". "3." and "3.4." work too.
NUMBERED = re.compile(r"^(\d{1,2}(?:\.\d{1,3})*)\.?\s+(\S.*)$")
CONTENTS = re.compile(r"^(table of )?contents?$", re.IGNORECASE)


class UnreadableFile(Exception):
    """The file cannot be read. The message is written for the person who uploaded it."""


@dataclass
class Block:
    """A heading or a paragraph, in reading order."""

    text: str
    page: int | None = None  # Word files have no fixed pages
    level: int | None = None  # 1 for "3", 2 for "3.4". None means it is not a heading


@dataclass
class SectionText:
    heading_path: list[str]
    page_start: int | None
    page_end: int | None
    paragraphs: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.paragraphs)


def build_sections(blocks: Iterable[Block]) -> list[SectionText]:
    sections: list[SectionText] = []
    path: list[tuple[int, str]] = []  # the open headings, such as [(1, "3 During"), (2, "3.4 ...")]
    current = SectionText([], None, None)

    def close(next_level: int | None) -> None:
        if not current.paragraphs and path:
            # "3 During the meeting" followed by "3.1 ..." has no text of its own, and its name
            # stays in the path of 3.1. A heading with nothing below it can be a requirement
            # by itself, so keep its words. Nothing in the document may disappear silently.
            level, title = path[-1]
            is_parent = next_level is not None and next_level > level
            if not is_parent and not CONTENTS.match(title):
                current.paragraphs.append(title)
        if current.paragraphs:
            sections.append(current)

    for block in blocks:
        if block.level is not None:
            close(block.level)
            path = [entry for entry in path if entry[0] < block.level]
            path.append((block.level, block.text))
            current = SectionText([title for _, title in path], block.page, block.page)
        else:
            if current.page_start is None:
                current.page_start = block.page
            current.page_end = block.page
            current.paragraphs.append(block.text)
    close(None)
    return sections
