import io

import pytest
from pypdf import PdfWriter

from planwright.core.errors import UnreadableFileError
from planwright.ingestion.extract import extract_text
from planwright.ingestion.sections import split_sections


def test_sections_carry_heading_path_and_line_numbers():
    text = "intro\n\n# A\n\nfirst\n\n## B\nsecond\nthird\n# C\nlast"
    sections = split_sections(text, 1000)
    assert [(s.heading, s.line_start, s.line_end, s.text) for s in sections] == [
        ("Introduction", 1, 1, "intro"),
        ("A", 5, 5, "first"),
        ("A > B", 8, 9, "second\nthird"),
        ("C", 11, 11, "last"),
    ]


def test_hash_lines_inside_code_fences_are_not_headings():
    text = "# Setup\n```sh\n# install\nrun\n```\nafter"
    assert [s.heading for s in split_sections(text, 1000)] == ["Setup"]


def test_long_sections_split_without_losing_or_repeating_text():
    lines = [f"line {n} has some words" for n in range(400)]
    sections = split_sections("# Long\n" + "\n".join(lines), 500)
    assert len(sections) > 10
    assert "\n".join(s.text for s in sections).split("\n") == lines
    source = ("# Long\n" + "\n".join(lines)).split("\n")
    for section in sections:
        assert "\n".join(source[section.line_start - 1 : section.line_end]) == section.text


def test_unreadable_files_are_explained():
    blank = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.write(blank)
    for name, content in [
        ("a.docx", b"x"),
        ("a.md", b"\xff\xfe\x00"),
        ("a.pdf", b"nope"),
        ("a.pdf", blank.getvalue()),
    ]:
        with pytest.raises(UnreadableFileError):
            extract_text(name, content)
