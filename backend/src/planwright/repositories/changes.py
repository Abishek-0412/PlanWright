from __future__ import annotations

import sqlite3

from planwright.core.errors import NotFoundError
from planwright.domain import Change, ChangeMessage, ChangeState


def _to_change(row: sqlite3.Row) -> Change:
    values = dict(row)
    return Change(**values, state=ChangeState.model_validate_json(values.pop("state_json")))


class ChangeRepository:
    def __init__(self, connection: sqlite3.Connection):
        self._db = connection

    def list(self, project_id: int) -> list[Change]:
        rows = self._db.execute(
            "SELECT * FROM changes WHERE project_id = ? ORDER BY updated_at DESC, id DESC", (project_id,)
        )
        return [_to_change(row) for row in rows]

    def get(self, change_id: int) -> Change:
        row = self._db.execute("SELECT * FROM changes WHERE id = ?", (change_id,)).fetchone()
        if row is None:
            raise NotFoundError("This change no longer exists.")
        return _to_change(row)

    def create(self, project_id: int) -> Change:
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO changes (project_id, title, state_json) VALUES (?, 'New change', ?)",
                (project_id, ChangeState().model_dump_json()),
            )
        return self.get(cursor.lastrowid)

    def save(self, change: Change) -> None:
        with self._db:
            self._db.execute(
                """UPDATE changes SET title = ?, state_json = ?,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = ?""",
                (change.title, change.state.model_dump_json(), change.id),
            )

    def delete(self, change_id: int) -> None:
        self.get(change_id)
        with self._db:
            self._db.execute("DELETE FROM changes WHERE id = ?", (change_id,))

    def messages(self, change_id: int) -> list[ChangeMessage]:
        rows = self._db.execute(
            "SELECT role, content FROM change_messages WHERE change_id = ? ORDER BY id", (change_id,)
        )
        return [ChangeMessage(**dict(row)) for row in rows]

    def add_message(self, change_id: int, message: ChangeMessage) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO change_messages (change_id, role, content) VALUES (?, ?, ?)",
                (change_id, message.role, message.content),
            )
