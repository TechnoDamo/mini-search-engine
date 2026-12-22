"""SQLite connections, migrations and transaction ownership.

Database opens independent WAL connections (never shared between threads).
SQLiteUnitOfWork provides a context manager that begins a transaction,
commits on success, rolls back on any exception, and always closes the
connection.
"""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Self

from filelock import FileLock


def utcnow() -> str:
    return datetime.now(UTC).isoformat()


class Database:
    """Create independent WAL connections; never share connections between threads."""

    def __init__(self, path: Path, busy_timeout_ms: int = 5000):
        self.busy_timeout_ms = busy_timeout_ms
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with (
            FileLock(str(path) + ".migration.lock", timeout=5),
            closing(self.connect()) as connection,
        ):
            connection.execute("PRAGMA journal_mode=WAL")
            exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE name='system_schema_migrations'"
            ).fetchone()
            applied = (
                {
                    row[0]
                    for row in connection.execute("SELECT version FROM system_schema_migrations")
                }
                if exists
                else set()
            )
            for migration in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
                version = int(migration.name.split("_")[0])
                if version not in applied:
                    script = migration.read_text()
                    connection.executescript(
                        "BEGIN IMMEDIATE;\n"
                        + script
                        + f"\nINSERT OR IGNORE INTO system_schema_migrations VALUES({version},strftime('%Y-%m-%dT%H:%M:%fZ','now'));\nCOMMIT;"
                    )

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=self.busy_timeout_ms / 1000)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute(f"PRAGMA busy_timeout={int(self.busy_timeout_ms)}")
        return connection


class SQLiteUnitOfWork:
    """Own one transaction; exceptions always roll back, repositories never commit."""

    def __init__(self, database: Database, write: bool = True):
        self.database, self.write = database, write

    def __enter__(self) -> Self:
        self.connection = self.database.connect()
        self.connection.execute("BEGIN IMMEDIATE" if self.write else "BEGIN")
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            if kind is None:
                self.connection.commit()
            else:
                self.connection.rollback()
        finally:
            self.connection.close()
