from __future__ import annotations

import sqlite3

from planwright.core.errors import NotFoundError
from planwright.domain import Document, Section, SectionNote
from planwright.ingestion.sections import ParsedSection

_SECTION_COLUMNS = """s.id, s.document_id, d.name AS document, s.heading, s.line_start, s.line_end,
    s.text, s.note_json FROM sections s JOIN documents d ON d.id = s.document_id"""
_DOCUMENT_QUERY = """SELECT d.*, (SELECT COUNT(*) FROM sections s WHERE s.document_id = d.id)
    AS section_count FROM documents d"""


def _to_section(row: sqlite3.Row) -> Section:
    values = dict(row)
    note_json = values.pop("note_json")
    return Section(**values, note=SectionNote.model_validate_json(note_json) if note_json else None)


class DocumentRepository:
    """Documents and the sections they are made of."""

    def __init__(self, connection: sqlite3.Connection):
        self._db = connection

    def list(self, project_id: int) -> list[Document]:
        rows = self._db.execute(f"{_DOCUMENT_QUERY} WHERE d.project_id = ? ORDER BY d.name", (project_id,))
        return [Document(**dict(row)) for row in rows]

    def get(self, document_id: int) -> Document:
        row = self._db.execute(f"{_DOCUMENT_QUERY} WHERE d.id = ?", (document_id,)).fetchone()
        if row is None:
            raise NotFoundError("This document no longer exists.")
        return Document(**dict(row))

    def save(self, project_id: int, name: str, size_bytes: int, sections: list[ParsedSection]) -> Document:
        """Create the document, or replace the one with the same name.

        Unchanged sections keep their map note and embedding, so an edit costs only what it touched.
        """
        with self._db:
            document_id = self._db.execute(
                """INSERT INTO documents (project_id, name, size_bytes) VALUES (?, ?, ?)
                ON CONFLICT (project_id, name) DO UPDATE SET size_bytes = excluded.size_bytes,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                RETURNING id""",
                (project_id, name, size_bytes),
            ).fetchone()[0]
            previous = {
                (row["heading"], row["text"]): (row["note_json"], row["embedding"], row["embedding_model"])
                for row in self._db.execute("SELECT * FROM sections WHERE document_id = ?", (document_id,))
            }
            self._db.execute("DELETE FROM sections WHERE document_id = ?", (document_id,))
            self._db.executemany(
                """INSERT INTO sections (document_id, position, heading, line_start, line_end, text,
                    note_json, embedding, embedding_model) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    (document_id, position, s.heading, s.line_start, s.line_end, s.text)
                    + previous.get((s.heading, s.text), (None, None, None))
                    for position, s in enumerate(sections)
                ],
            )
        return self.get(document_id)

    def delete(self, document_id: int) -> None:
        self.get(document_id)
        with self._db:
            self._db.execute("DELETE FROM documents WHERE id = ?", (document_id,))

    def sections(self, project_id: int) -> list[Section]:
        rows = self._db.execute(
            f"SELECT {_SECTION_COLUMNS} WHERE d.project_id = ? ORDER BY d.name, s.position", (project_id,)
        )
        return [_to_section(row) for row in rows]

    def save_notes(self, notes: dict[int, SectionNote]) -> None:
        with self._db:
            self._db.executemany(
                "UPDATE sections SET note_json = ? WHERE id = ?",
                [(note.model_dump_json(), section_id) for section_id, note in notes.items()],
            )

    def keyword_search(self, project_id: int, fts_query: str, limit: int) -> list[int]:
        rows = self._db.execute(
            """SELECT s.id FROM sections_fts f
            JOIN sections s ON s.id = f.rowid JOIN documents d ON d.id = s.document_id
            WHERE sections_fts MATCH ? AND d.project_id = ?
            ORDER BY bm25(sections_fts, 3.0, 1.0) LIMIT ?""",
            (fts_query, project_id, limit),
        )
        return [row["id"] for row in rows]

    def without_embedding(self, project_id: int, model: str) -> list[Section]:
        rows = self._db.execute(
            f"""SELECT {_SECTION_COLUMNS} WHERE d.project_id = ?
            AND (s.embedding IS NULL OR s.embedding_model IS NOT ?)""",
            (project_id, model),
        )
        return [_to_section(row) for row in rows]

    def save_embeddings(self, model: str, vectors: dict[int, bytes]) -> None:
        with self._db:
            self._db.executemany(
                "UPDATE sections SET embedding = ?, embedding_model = ? WHERE id = ?",
                [(vector, model, section_id) for section_id, vector in vectors.items()],
            )

    def embeddings(self, project_id: int, model: str) -> list[tuple[int, bytes]]:
        rows = self._db.execute(
            """SELECT s.id, s.embedding FROM sections s JOIN documents d ON d.id = s.document_id
            WHERE d.project_id = ? AND s.embedding_model = ?""",
            (project_id, model),
        )
        return [(row["id"], row["embedding"]) for row in rows]
