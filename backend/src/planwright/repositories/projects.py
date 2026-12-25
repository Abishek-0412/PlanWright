from __future__ import annotations

import sqlite3

from planwright.core.errors import ConflictError, NotFoundError
from planwright.domain import Project


class ProjectRepository:
    def __init__(self, connection: sqlite3.Connection):
        self._db = connection

    def list(self) -> list[Project]:
        rows = self._db.execute("SELECT * FROM projects ORDER BY created_at DESC, id DESC")
        return [Project(**row) for row in map(dict, rows)]

    def get(self, project_id: int) -> Project:
        row = self._db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if row is None:
            raise NotFoundError("This project no longer exists.")
        return Project(**dict(row))

    def create(self, name: str, is_sample: bool = False) -> Project:
        try:
            with self._db:
                cursor = self._db.execute(
                    "INSERT INTO projects (name, is_sample) VALUES (?, ?)", (name, int(is_sample))
                )
        except sqlite3.IntegrityError as error:
            raise ConflictError(f'A project named "{name}" already exists.') from error
        return self.get(cursor.lastrowid)

    def set_code_path(self, project_id: int, code_path: str | None) -> Project:
        self.get(project_id)
        with self._db:
            self._db.execute("UPDATE projects SET code_path = ? WHERE id = ?", (code_path, project_id))
        return self.get(project_id)

    def delete(self, project_id: int) -> None:
        self.get(project_id)
        with self._db:
            self._db.execute("DELETE FROM projects WHERE id = ?", (project_id,))
