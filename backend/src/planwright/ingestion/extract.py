"""Turns an uploaded file into text. PDF pages become headings so they can be cited."""

import io
from pathlib import PurePath

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from planwright.core.errors import UnreadableFileError

TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | {".pdf"}


def extract_text(name: str, content: bytes) -> str:
    suffix = PurePath(name).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise UnreadableFileError(f"{name}: use a Markdown, text or PDF file.")
    text = _pdf_text(name, content) if suffix == ".pdf" else _plain_text(name, content)
    if not text.strip():
        raise UnreadableFileError(f"{name}: no text found. Scanned PDFs need text recognition first.")
    return text


def _plain_text(name: str, content: bytes) -> str:
    try:
        return content.decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError as error:
        raise UnreadableFileError(f"{name}: save the file as UTF-8 text and try again.") from error


def _pdf_text(name: str, content: bytes) -> str:
    try:
        pages = [page.extract_text() for page in PdfReader(io.BytesIO(content)).pages]
    except (PyPdfError, ValueError, KeyError) as error:
        raise UnreadableFileError(f"{name}: this PDF is damaged or password protected.") from error
    return "\n\n".join(f"# Page {number}\n\n{text}" for number, text in enumerate(pages, 1) if text.strip())
