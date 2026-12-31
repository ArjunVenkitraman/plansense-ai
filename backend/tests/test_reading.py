"""Small documents made here, each with one thing that real requirements documents do."""

from pathlib import Path

import docx
import pytest
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from app.reading import SectionText, UnreadableFile, read_file
from app.reading.sections import Block, build_sections

SAMPLE = Path(__file__).parents[2] / "frontend/src/assets/vagai-srs-sample.pdf"
BODY = "The moderator shall write what people say while they are speaking in the meeting"

# Text, font size and bold. None starts a new page.
Row = tuple[str, int, bool] | None


def write_pdf(path: Path, rows: list[Row], header: str = "") -> Path:
    canvas = Canvas(str(path), pagesize=A4)
    page, y = 1, 750

    def start_page() -> None:
        if header:
            canvas.setFont("Helvetica", 9)
            canvas.drawString(70, 810, f"{header} Page {page}")

    start_page()
    for row in rows:
        if row is None:
            canvas.showPage()
            page, y = page + 1, 750
            start_page()
            continue
        text, size, bold = row
        canvas.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        canvas.drawString(70, y, text)
        y -= round(size * 1.3)
    canvas.save()
    return path


def outline(sections: list[SectionText]) -> list[tuple[str, int | None, int | None]]:
    return [(" > ".join(s.heading_path), s.page_start, s.page_end) for s in sections]


# --- sections ---


def test_a_parent_heading_stays_in_the_path_and_a_lonely_heading_keeps_its_words() -> None:
    sections = build_sections(
        [
            Block("Title page"),
            Block("1 Features", level=1),
            Block("1.1 Search", level=2),
            Block("People shall search."),
            Block("1.2 The app shall export to Excel", level=2),
            Block("2 Limits", level=1),
            Block("At most 20 people."),
        ]
    )

    assert [(section.heading_path, section.text) for section in sections] == [
        ([], "Title page"),
        (["1 Features", "1.1 Search"], "People shall search."),
        (
            ["1 Features", "1.2 The app shall export to Excel"],
            "1.2 The app shall export to Excel",
        ),
        (["2 Limits"], "At most 20 people."),
    ]


# --- PDF ---


def test_the_sample_document_is_read_with_its_pages() -> None:
    sections, picture_pages = read_file(SAMPLE)

    timer = next(section for section in sections if "3.4 Topic timer" in section.heading_path)
    assert timer.heading_path == ["3 During the meeting", "3.4 Topic timer"]
    assert timer.text == "The moderator shall warn the group when a topic runs over."
    assert (timer.page_start, timer.page_end) == (2, 2)
    assert picture_pages == []


def test_pdf_headings_are_found_by_number_and_by_look(tmp_path: Path) -> None:
    rows: list[Row] = [
        ("Software Requirements", 24, True),
        ("1. Introduction", 16, True),
        (BODY, 11, False),
        ("1.1 Purpose", 11, False),  # looks like normal text, but reads like a title
        (BODY, 11, False),
        ("1.2 The host shall end it", 11, False),  # a numbered requirement, not a title
        (BODY, 11, False),
        ("2. Privacy", 16, True),
        (BODY, 11, False),
        ("Recordings", 11, True),  # no number, so it belongs to the heading above
        (BODY, 11, False),
    ]

    sections, _ = read_file(write_pdf(tmp_path / "srs.pdf", rows))

    assert outline(sections) == [
        ("", 1, 1),
        ("1. Introduction", 1, 1),
        ("1. Introduction > 1.1 Purpose", 1, 1),
        ("2. Privacy", 1, 1),
        ("2. Privacy > Recordings", 1, 1),
    ]
    assert "1.2 The host shall end it" in sections[2].text


def test_headers_and_the_table_of_contents_are_left_out(tmp_path: Path) -> None:
    contents: list[Row] = [(f"{n}. Part {n} ........ {n}", 11, False) for n in range(1, 7)]
    pages: list[Row] = []
    for number in range(1, 4):
        pages += [None, (f"{number}. Part {number}", 16, True), (BODY, 11, False)]

    path = write_pdf(tmp_path / "srs.pdf", contents + pages, header="Vagai SRS")
    sections, _ = read_file(path)

    assert outline(sections) == [("1. Part 1", 2, 2), ("2. Part 2", 3, 3), ("3. Part 3", 4, 4)]
    assert {section.text for section in sections} == {BODY}


def test_a_sentence_over_two_lines_and_two_pages_stays_one_sentence(tmp_path: Path) -> None:
    rows: list[Row] = [
        ("1. Notes", 16, True),
        (BODY, 11, False),
        ("and save it with the", 11, False),
        None,
        ("name of the speaker.", 11, False),
    ]

    [section], _ = read_file(write_pdf(tmp_path / "srs.pdf", rows))

    assert section.text == f"{BODY} and save it with the name of the speaker."


def test_a_pdf_table_keeps_each_row_together(tmp_path: Path) -> None:
    path = tmp_path / "srs.pdf"
    canvas = Canvas(str(path), pagesize=A4)
    canvas.grid([70, 150, 400], [600, 630, 660])
    for x, y, text in [(75, 640, "ID"), (155, 640, "Requirement"),
                       (75, 610, "R1"), (155, 610, "People shall sign in.")]:  # fmt: skip
        canvas.drawString(x, y, text)
    canvas.save()

    [section], _ = read_file(path)

    assert section.text == "ID | Requirement\nR1 | People shall sign in."


def draw_picture_page(canvas: Canvas, tmp_path: Path) -> None:
    from PIL import Image

    picture = tmp_path / "scan.png"
    Image.new("RGB", (20, 20), "white").save(picture)
    canvas.drawImage(ImageReader(str(picture)), 0, 0, *A4)
    canvas.showPage()


def test_a_scan_is_refused(tmp_path: Path) -> None:
    canvas = Canvas(str(tmp_path / "scan.pdf"), pagesize=A4)
    draw_picture_page(canvas, tmp_path)
    canvas.save()

    with pytest.raises(UnreadableFile, match="This file is a scan"):
        read_file(tmp_path / "scan.pdf")


def test_one_scanned_page_is_reported(tmp_path: Path) -> None:
    canvas = Canvas(str(tmp_path / "srs.pdf"), pagesize=A4)
    canvas.drawString(70, 700, BODY)
    canvas.showPage()
    draw_picture_page(canvas, tmp_path)
    canvas.save()

    _, picture_pages = read_file(tmp_path / "srs.pdf")

    assert picture_pages == [2]


def test_a_locked_pdf_is_refused(tmp_path: Path) -> None:
    canvas = Canvas(str(tmp_path / "locked.pdf"), encrypt="secret")
    canvas.drawString(70, 700, BODY)
    canvas.save()

    with pytest.raises(UnreadableFile, match="locked with a password"):
        read_file(tmp_path / "locked.pdf")


@pytest.mark.parametrize("name", ["broken.pdf", "broken.docx"])
def test_a_damaged_file_is_refused(tmp_path: Path, name: str) -> None:
    path = tmp_path / name
    path.write_bytes(b"%PDF-1.7 and then nothing useful")

    with pytest.raises(UnreadableFile, match="damaged"):
        read_file(path)


def test_a_very_long_pdf_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.reading.pdf.MAX_PAGES", 1)

    with pytest.raises(UnreadableFile, match="has 2 pages"):
        read_file(write_pdf(tmp_path / "long.pdf", [(BODY, 11, False), None, (BODY, 11, False)]))


# --- Word ---


def test_word_headings_lists_and_tables(tmp_path: Path) -> None:
    document = docx.Document()
    document.add_paragraph("Title page")
    document.add_heading("3 During the meeting", 1)
    document.add_heading("3.4 Topic timer", 2)
    document.add_paragraph("The moderator shall warn the group.")
    document.add_paragraph("Two minutes before the end", style="List Bullet")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "R1", "Must have"
    document.save(str(tmp_path / "srs.docx"))

    sections, picture_pages = read_file(tmp_path / "srs.docx")

    assert outline(sections) == [
        ("", None, None),
        ("3 During the meeting > 3.4 Topic timer", None, None),
    ]
    assert sections[1].text == (
        "The moderator shall warn the group.\n• Two minutes before the end\nR1 | Must have"
    )
    assert picture_pages == []


def test_automatic_word_numbers_are_added_back(tmp_path: Path) -> None:
    document = docx.Document()
    for text, level in [("Before", 1), ("Create", 2), ("Agenda", 2), ("During", 1), ("Join", 2)]:
        heading = document.add_heading(text, level)
        number = heading._p.get_or_add_pPr().get_or_add_numPr()
        number.get_or_add_numId().val = 1
    document.save(str(tmp_path / "srs.docx"))

    sections, _ = read_file(tmp_path / "srs.docx")

    assert [section.heading_path for section in sections] == [
        ["1 Before", "1.1 Create"],
        ["1 Before", "1.2 Agenda"],
        ["2 During", "2.1 Join"],
    ]


def test_text_from_track_changes_is_kept_and_deleted_text_is_not(tmp_path: Path) -> None:
    document = docx.Document()
    paragraph = document.add_paragraph("The notes shall be ")
    for tag, text_tag, text in [("w:ins", "w:t", "emailed."), ("w:del", "w:delText", "printed.")]:
        change, run, letters = OxmlElement(tag), OxmlElement("w:r"), OxmlElement(text_tag)
        letters.text = text
        run.append(letters)
        change.append(run)
        paragraph._p.append(change)
    assert paragraph._p.find(qn("w:ins")) is not None
    document.save(str(tmp_path / "srs.docx"))

    [section], _ = read_file(tmp_path / "srs.docx")

    assert section.text == "The notes shall be emailed."


def test_an_empty_word_file_is_refused(tmp_path: Path) -> None:
    docx.Document().save(str(tmp_path / "empty.docx"))

    with pytest.raises(UnreadableFile, match="no text"):
        read_file(tmp_path / "empty.docx")
