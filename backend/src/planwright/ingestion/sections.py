"""Splits a document at its headings, keeping line numbers so every claim can point at its source.

Sections never overlap: together they are the whole document, which is what makes coverage countable.
"""

import re
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

_HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


@dataclass(frozen=True)
class ParsedSection:
    heading: str
    line_start: int
    line_end: int
    text: str


def split_sections(text: str, max_chars: int) -> list[ParsedSection]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_chars, chunk_overlap=0, add_start_index=True, separators=["\n\n", "\n", " ", ""]
    )
    sections = []
    for heading, first_line, body in _heading_blocks(text):
        if not body.strip():
            continue
        for piece in splitter.create_documents([body]):
            line_start = first_line + body.count("\n", 0, piece.metadata["start_index"])
            line_end = line_start + piece.page_content.count("\n")
            sections.append(ParsedSection(heading, line_start, line_end, piece.page_content))
    return sections


def _heading_blocks(text: str) -> list[tuple[str, int, str]]:
    """(heading path, first body line number, body) for each heading."""
    blocks = []
    path: list[tuple[int, str]] = []
    body: list[str] = []
    body_start = 1
    open_fence: str | None = None

    def close_block() -> None:
        blocks.append((" > ".join(title for _, title in path) or "Introduction", body_start, "\n".join(body)))

    for number, line in enumerate(text.split("\n"), 1):
        fence = _FENCE.match(line)
        if fence:
            marker = fence.group(1)
            if open_fence is None:
                open_fence = marker
            elif marker[0] == open_fence[0] and len(marker) >= len(open_fence):
                open_fence = None
        heading = None if open_fence or fence else _HEADING.match(line)
        if heading is None:
            body.append(line)
            continue
        close_block()
        level = len(heading.group(1))
        path = [entry for entry in path if entry[0] < level] + [(level, heading.group(2))]
        body, body_start = [], number + 1
    close_block()
    return blocks
