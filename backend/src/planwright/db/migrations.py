"""Numbered SQL files in db/migrations/ are the single source of the schema.

Each runs once, in order; PRAGMA user_version holds the last one applied. Never edit an applied file.
"""

from pathlib import Path

from planwright.db.connection import connect

MIGRATIONS_DIR = Path(__file__).with_name("migrations")


def migrate(db_path: Path) -> int:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = connect(db_path)
    try:
        connection.execute("PRAGMA journal_mode = WAL")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            file_version = int(path.name[:4])
            if file_version <= version:
                continue
            connection.executescript(
                f"BEGIN;\n{path.read_text()}\nPRAGMA user_version = {file_version};\nCOMMIT;"
            )
            version = file_version
        return version
    finally:
        connection.close()
