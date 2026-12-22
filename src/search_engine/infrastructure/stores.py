"""SQLite adapters for core document, collection and snapshot use cases.

Contains store classes that implement the application-owned Protocol contracts:
SQLiteDocumentStore (atomic CRUD with activity recording), SQLiteCollectionStore
(explicit local and dynamic web membership), SQLiteSearchStore (consistent-read
snapshot for searching), SQLiteIndexStore (full rebuild), and SQLiteActivityStore
(read and clear).
"""

import json
from builtins import list as builtin_list
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import asdict

from search_engine.domain.models import (
    ActivityEvent,
    ActivityType,
    AppError,
    Collection,
    CollectionType,
)
from search_engine.infrastructure.database import Database, SQLiteUnitOfWork, utcnow
from search_engine.infrastructure.repositories import (
    SQLiteDocumentRepository,
    activity,
    effective_documents,
    lookup,
)


class SQLiteCollectionStore:
    """Manage explicit local membership and dynamically resolved web membership."""

    def __init__(self, database: Database):
        self.database = database

    def create(self, name: str, type: str = "mixed") -> dict:
        if not name.strip():
            raise AppError("invalid_name")
        with SQLiteUnitOfWork(self.database) as uow:
            now = utcnow()
            cursor = uow.connection.execute(
                "INSERT INTO collections(name,type_id,created_at,updated_at) VALUES(?,?,?,?)",
                (name.strip(), lookup(uow.connection, "collection_types", type), now, now),
            )
            activity(uow.connection, "add", {"collection_id": cursor.lastrowid})
            assert cursor.lastrowid is not None
            return asdict(Collection(cursor.lastrowid, name.strip(), CollectionType(type)))

    def list(self, limit: int = 50, offset: int = 0) -> dict:
        with SQLiteUnitOfWork(self.database, False) as uow:
            total = uow.connection.execute("SELECT COUNT(*) FROM collections").fetchone()[0]
            rows = uow.connection.execute(
                "SELECT c.id,c.name,t.name AS type FROM collections c JOIN collection_types t ON t.id=c.type_id ORDER BY c.id LIMIT ? OFFSET ?",
                (limit, offset),
            )
            return {
                "items": [
                    asdict(Collection(row["id"], row["name"], CollectionType(row["type"])))
                    for row in rows
                ],
                "total": total,
                "limit": limit,
                "offset": offset,
            }

    def update(self, collection_id: int, name: str, type: str) -> dict:
        if not name.strip():
            raise AppError("invalid_name")
        with SQLiteUnitOfWork(self.database) as uow:
            c = uow.connection
            effective_documents(c, collection_id)
            type_id = lookup(c, "collection_types", type)
            if (
                type == "web"
                and c.execute(
                    "SELECT 1 FROM collection_documents WHERE collection_id=?", (collection_id,)
                ).fetchone()
            ):
                raise AppError(
                    "invalid_type",
                    "Remove local members before changing to a web-only collection",
                    409,
                )
            if (
                type == "local"
                and c.execute(
                    "SELECT 1 FROM collection_web_resources WHERE collection_id=?", (collection_id,)
                ).fetchone()
            ):
                raise AppError(
                    "invalid_type",
                    "Remove web members before changing to a local-only collection",
                    409,
                )
            c.execute(
                "UPDATE collections SET name=?,type_id=?,updated_at=? WHERE id=?",
                (name.strip(), type_id, utcnow(), collection_id),
            )
            activity(c, "edit", {"collection_id": collection_id})
        return asdict(Collection(collection_id, name.strip(), CollectionType(type)))

    def members(self, collection_id: int) -> builtin_list[int]:
        with SQLiteUnitOfWork(self.database, False) as uow:
            return sorted(effective_documents(uow.connection, collection_id))

    def document(self, collection_id: int, document_id: int, remove: bool = False) -> None:
        with SQLiteUnitOfWork(self.database) as uow:
            effective_documents(uow.connection, collection_id)
            doc = SQLiteDocumentRepository(uow.connection).get(document_id)
            if doc.web_resource_id:
                raise AppError("invalid_membership", "Use web-resource membership for web pages")
            if remove:
                uow.connection.execute(
                    "DELETE FROM collection_documents WHERE collection_id=? AND document_id=?",
                    (collection_id, document_id),
                )
            else:
                uow.connection.execute(
                    "INSERT OR IGNORE INTO collection_documents VALUES(?,?)",
                    (collection_id, document_id),
                )
            activity(
                uow.connection,
                "membership",
                {"collection_id": collection_id, "document_id": document_id, "remove": remove},
            )

    def impact(self, collection_id: int) -> dict:
        with SQLiteUnitOfWork(self.database, False) as uow:
            members = effective_documents(uow.connection, collection_id)
            others: set[int] = set()
            for row in uow.connection.execute(
                "SELECT id FROM collections WHERE id<>?", (collection_id,)
            ):
                others.update(effective_documents(uow.connection, row[0]))
            return {"exclusive": sorted(members - others), "shared": sorted(members & others)}

    def delete(
        self,
        collection_id: int,
        exclusive: bool = False,
        shared: bool = False,
        confirm: bool = False,
    ) -> None:
        if shared and (not exclusive or not confirm):
            raise AppError(
                "confirmation_required",
                "Shared deletion requires exclusive deletion and confirmation",
            )
        with SQLiteUnitOfWork(self.database) as uow:
            members = effective_documents(uow.connection, collection_id)
            others: set[int] = set()
            for row in uow.connection.execute(
                "SELECT id FROM collections WHERE id<>?", (collection_id,)
            ):
                others.update(effective_documents(uow.connection, row[0]))
            deleting = members if shared else members - others if exclusive else set()
            for document_id in deleting:
                SQLiteDocumentRepository(uow.connection).delete(document_id)
            uow.connection.execute("DELETE FROM collections WHERE id=?", (collection_id,))
            activity(
                uow.connection,
                "delete",
                {"collection_id": collection_id, "documents": sorted(deleting)},
            )


class SQLiteDocumentStore:
    """Own document transactions and atomic activity recording."""

    def __init__(self, database: Database):
        self.database = database

    def save(self, title, text, tokens, document_id=None, format="TXT", filename=None):
        with SQLiteUnitOfWork(self.database) as uow:
            repository = SQLiteDocumentRepository(uow.connection)
            if document_id is not None and repository.get(document_id).web_resource_id is not None:
                raise AppError("web_document", "Refresh web documents from their source")
            result = repository.save(title, text, tokens, document_id, format, filename)
            activity(uow.connection, "edit" if document_id else "add", {"document_id": result.id})
            return asdict(result)

    def get(self, document_id):
        with SQLiteUnitOfWork(self.database, False) as uow:
            result = asdict(SQLiteDocumentRepository(uow.connection).get(document_id))
            metadata = uow.connection.execute(
                "SELECT original_filename,created_at,updated_at FROM content_documents WHERE id=?",
                (document_id,),
            ).fetchone()
            result.update(dict(metadata))
            result["original_url"] = None
            if result["web_resource_id"] is not None:
                row = uow.connection.execute(
                    "SELECT canonical_url FROM web_resources WHERE id=?",
                    (result["web_resource_id"],),
                ).fetchone()
                result["original_url"] = row[0] if row else None
            return result

    def list(self, limit=50, offset=0):
        with SQLiteUnitOfWork(self.database, False) as uow:
            total = uow.connection.execute("SELECT COUNT(*) FROM content_documents").fetchone()[0]
            items = [
                asdict(SQLiteDocumentRepository(uow.connection).get(row[0]))
                for row in uow.connection.execute(
                    "SELECT id FROM content_documents ORDER BY id LIMIT ? OFFSET ?", (limit, offset)
                )
            ]
            return {"items": items, "total": total, "limit": limit, "offset": offset}

    def delete(self, document_id):
        with SQLiteUnitOfWork(self.database) as uow:
            SQLiteDocumentRepository(uow.connection).delete(document_id)
            activity(uow.connection, "delete", {"document_id": document_id})


class SQLiteSearchStore:
    """Keep one read transaction open across scope, statistics, postings and snippets."""

    def __init__(self, database: Database):
        self.database = database

    @contextmanager
    def snapshot(self, query, tokens):
        with SQLiteUnitOfWork(self.database, False) as uow:
            c = uow.connection
            scoped = None
            if query.collections:
                scoped = set()
                for collection_id in query.collections:
                    scoped.update(effective_documents(c, collection_id))
            clause = {
                "all": "",
                "local": "WHERE web_resource_id IS NULL",
                "web": "WHERE web_resource_id IS NOT NULL",
            }[query.source]
            documents = {
                row["id"]: dict(row)
                for row in c.execute(
                    f"SELECT id,title,text,token_count FROM content_documents {clause}"
                )
                if scoped is None or row["id"] in scoped
            }
            scope = json.dumps(list(documents))
            count, average = c.execute(
                "SELECT COUNT(*),COALESCE(AVG(token_count),0) FROM content_documents WHERE id IN (SELECT value FROM json_each(?))",
                (scope,),
            ).fetchone()
            postings: dict[str, dict[int, set[int]]] = defaultdict(lambda: defaultdict(set))
            for term in set(tokens):
                for row in c.execute(
                    "SELECT p.document_id,p.position FROM search_postings p JOIN search_terms t ON t.id=p.term_id WHERE p.document_id IN (SELECT value FROM json_each(?)) AND t.normalized_term=?",
                    (scope, term),
                ):
                    postings[term][row[0]].add(row[1])
            yield documents, postings, count, average

    def record_search(self, query):
        with SQLiteUnitOfWork(self.database) as uow:
            activity(
                uow.connection,
                "search",
                {
                    "query": query.text,
                    "mode": query.mode,
                    "source": query.source,
                    "collections": query.collections,
                },
            )


class SQLiteIndexStore:
    """Map stored text and atomic positional-index replacement."""

    def __init__(self, database: Database):
        self.database = database

    def documents(self):
        with SQLiteUnitOfWork(self.database, False) as uow:
            return [
                (row[0], row[1])
                for row in uow.connection.execute("SELECT id,text FROM content_documents")
            ]

    def replace(self, prepared):
        with SQLiteUnitOfWork(self.database) as uow:
            uow.connection.execute("DELETE FROM search_postings")
            for document_id, tokens in prepared:
                SQLiteDocumentRepository(uow.connection).index(document_id, tokens)
                uow.connection.execute(
                    "UPDATE content_documents SET token_count=? WHERE id=?",
                    (len(tokens), document_id),
                )
            activity(uow.connection, "rebuild", {"documents": len(prepared)})

    def replace_in_transaction(self, connection, prepared):
        connection.execute("DELETE FROM search_postings")
        for document_id, tokens in prepared:
            SQLiteDocumentRepository(connection).index(document_id, tokens)
            connection.execute(
                "UPDATE content_documents SET token_count=? WHERE id=?", (len(tokens), document_id)
            )
        return {"documents": len(prepared)}


class SQLiteActivityStore:
    """Persisted activity reads and explicit clearing use independent transactions."""

    def __init__(self, database: Database):
        self.database = database

    def list(self, limit=50, offset=0):
        with SQLiteUnitOfWork(self.database, False) as uow:
            c = uow.connection
            total = c.execute("SELECT COUNT(*) FROM history_activities").fetchone()[0]
            items = [
                dict(row)
                for row in c.execute(
                    "SELECT a.id,t.name AS type,a.details_json,a.occurred_at,a.operation_id FROM history_activities a JOIN history_activity_types t ON t.id=a.type_id ORDER BY a.id DESC LIMIT ? OFFSET ?",
                    (limit, offset),
                )
            ]
            for item in items:
                event = ActivityEvent(item["id"], ActivityType(item["type"]), item["details_json"])
                item.update({"id": event.id, "type": event.type, "details_json": event.details})
            return {"items": items, "total": total, "limit": limit, "offset": offset}

    def clear(self):
        with SQLiteUnitOfWork(self.database) as uow:
            uow.connection.execute("DELETE FROM history_activities")
