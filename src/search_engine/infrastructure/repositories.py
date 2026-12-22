"""Explicit SQL mapping and reusable repository operations.

Provides helper functions (lookup, activity) and the SQLiteDocumentRepository
class for atomic document text and posting replacement. effective_documents
resolves collection membership including inherited web resources minus
persistent subtree exclusions.
"""

import json
import sqlite3

from search_engine.domain.models import AppError, Document, DocumentFormat, TokenOccurrence

from .database import utcnow


def lookup(connection: sqlite3.Connection, table: str, name: str) -> int:
    allowed = {
        "collection_types",
        "content_document_formats",
        "web_resource_types",
        "web_coverage_types",
        "web_indexing_statuses",
        "history_operation_types",
        "history_operation_statuses",
        "history_activity_types",
    }
    if table not in allowed:
        raise ValueError("Unknown lookup table")
    row = connection.execute(f"SELECT id FROM {table} WHERE name=?", (name,)).fetchone()
    if not row:
        raise AppError("invalid_type", f"Unknown {table}: {name}")
    return int(row[0])


def activity(
    connection: sqlite3.Connection, action: str, details: dict, operation_id: int | None = None
) -> None:
    connection.execute(
        "INSERT INTO history_activities(type_id,operation_id,details_json,occurred_at) VALUES(?,?,?,?)",
        (
            lookup(connection, "history_activity_types", action),
            operation_id,
            json.dumps(details),
            utcnow(),
        ),
    )


class SQLiteDocumentRepository:
    """Map documents and replace their complete positional postings atomically."""

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def get(self, document_id: int) -> Document:
        row = self.connection.execute(
            "SELECT d.*,f.name AS format FROM content_documents d JOIN content_document_formats f ON f.id=d.format_id WHERE d.id=?",
            (document_id,),
        ).fetchone()
        if row is None:
            raise AppError("not_found", "Document not found", 404)
        return Document(
            row["id"],
            row["title"],
            row["text"],
            row["token_count"],
            DocumentFormat(row["format"]),
            row["web_resource_id"],
        )

    def save(
        self,
        title: str,
        text: str,
        tokens: list[TokenOccurrence],
        document_id: int | None = None,
        format: str = "TXT",
        filename: str | None = None,
        resource_id: int | None = None,
    ) -> Document:
        now = utcnow()
        if document_id is None:
            cursor = self.connection.execute(
                "INSERT INTO content_documents(title,text,format_id,original_filename,web_resource_id,token_count,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
                (
                    title,
                    text,
                    lookup(self.connection, "content_document_formats", format),
                    filename,
                    resource_id,
                    len(tokens),
                    now,
                    now,
                ),
            )
            document_id = int(cursor.lastrowid or 0)
        else:
            self.get(document_id)
            self.connection.execute(
                "UPDATE content_documents SET title=?,text=?,token_count=?,updated_at=?,format_id=?,original_filename=COALESCE(?,original_filename) WHERE id=?",
                (
                    title,
                    text,
                    len(tokens),
                    now,
                    lookup(self.connection, "content_document_formats", format),
                    filename,
                    document_id,
                ),
            )
            self.connection.execute(
                "DELETE FROM search_postings WHERE document_id=?", (document_id,)
            )
        self.index(document_id, tokens)
        return self.get(document_id)

    def index(self, document_id: int, tokens: list[TokenOccurrence]) -> None:
        for token in tokens:
            self.connection.execute(
                "INSERT OR IGNORE INTO search_terms(normalized_term) VALUES(?)", (token.term,)
            )
            term_id = self.connection.execute(
                "SELECT id FROM search_terms WHERE normalized_term=?", (token.term,)
            ).fetchone()[0]
            self.connection.execute(
                "INSERT INTO search_postings VALUES(?,?,?,?,?)",
                (document_id, term_id, token.position, token.span.start, token.span.end),
            )

    def delete(self, document_id: int) -> None:
        self.get(document_id)
        self.connection.execute("DELETE FROM content_documents WHERE id=?", (document_id,))


def effective_documents(connection: sqlite3.Connection, collection_id: int) -> set[int]:
    """Resolve inherited web membership minus persistent subtree exclusions."""
    if not connection.execute("SELECT 1 FROM collections WHERE id=?", (collection_id,)).fetchone():
        raise AppError("not_found", "Collection not found", 404)
    rows = connection.execute(
        """WITH RECURSIVE
        included(id) AS (SELECT resource_id FROM collection_web_resources WHERE collection_id=?
          UNION SELECT w.id FROM web_resources w JOIN included i ON w.parent_id=i.id),
        excluded(id) AS (SELECT resource_id FROM collection_web_exclusions WHERE collection_id=?
          UNION SELECT w.id FROM web_resources w JOIN excluded e ON w.parent_id=e.id)
        SELECT document_id FROM collection_documents WHERE collection_id=?
        UNION SELECT id FROM content_documents WHERE web_resource_id IN (SELECT id FROM included EXCEPT SELECT id FROM excluded)""",
        (collection_id, collection_id, collection_id),
    )
    return {row[0] for row in rows}
