"""SQLite connections, migrations and transaction ownership."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Self


def utcnow() -> str:
    return datetime.now(UTC).isoformat()


class Database:
    """Create independent WAL connections; never share connections between threads."""

    def __init__(self, path: Path, busy_timeout_ms: int = 5000):
        self.busy_timeout_ms = busy_timeout_ms
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE name='system_schema_migrations'"
            ).fetchone()
            if not exists:
                connection.executescript(
                    Path(__file__).with_name("migrations").joinpath("001_initial.sql").read_text()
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
