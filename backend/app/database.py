"""SQLite database for uploaded documents and response times.

The questions are not saved because they can contain health details.
"""
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id         TEXT PRIMARY KEY,
    filename   TEXT NOT NULL,
    pages      INTEGER NOT NULL,
    clauses    INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS asks (
    id         INTEGER PRIMARY KEY,
    status     TEXT NOT NULL,
    latency_ms INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        with self.connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            with connection:  # commit, or rollback if there is an error
                yield connection
        finally:
            connection.close()

    def add_document(self, document_id: str, filename: str, pages: int, clauses: int) -> None:
        with self.connect() as db:
            db.execute(
                "INSERT INTO documents (id, filename, pages, clauses) VALUES (?, ?, ?, ?)",
                (document_id, filename, pages, clauses),
            )

    def get_document(self, document_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT id, filename, pages, clauses FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
        return dict(row) if row else None

    def delete_document(self, document_id: str) -> None:
        with self.connect() as db:
            db.execute("DELETE FROM documents WHERE id = ?", (document_id,))

    def expired_documents(self, hours: int) -> list[str]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT id FROM documents WHERE id != 'sample' AND created_at <= datetime('now', ?)",
                (f"-{hours} hours",),
            ).fetchall()
        return [row["id"] for row in rows]

    def log_ask(self, status: str, latency_ms: int) -> None:
        with self.connect() as db:
            db.execute("INSERT INTO asks (status, latency_ms) VALUES (?, ?)", (status, latency_ms))

    def stats(self) -> list[dict]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT status, COUNT(*) AS total, ROUND(AVG(latency_ms)) AS average_ms "
                "FROM asks GROUP BY status ORDER BY total DESC"
            ).fetchall()
        return [dict(row) for row in rows]
