"""Shared document, collection, index and snapshot-search use cases."""

from builtins import list as builtin_list
from collections import defaultdict
from dataclasses import asdict
from threading import Lock

from search_engine.config import Settings
from search_engine.domain.models import AppError, SearchMode, SearchQuery, SearchResult
from search_engine.domain.text import bm25, phrase_matches, snippet, tokenize
from search_engine.infrastructure.database import Database, SQLiteUnitOfWork, utcnow
from search_engine.infrastructure.repositories import (
    SQLiteDocumentRepository,
    activity,
    effective_documents,
    lookup,
)


class DocumentService:
    """Commit text, index and activity together; reject mutations during rebuild."""

    def __init__(self, database: Database, mutation_lock: Lock):
        self.database, self.mutation_lock = database, mutation_lock

    def save(
        self,
        title: str,
        text: str,
        document_id: int | None = None,
        format: str = "TXT",
        filename: str | None = None,
    ) -> dict:
        if not title.strip():
            raise AppError("invalid_title", "Enter a document title")
        if format == "HTML":
            raise AppError("invalid_format", "HTML is reserved for acquired web pages")
        tokens = tokenize(text)
        if not self.mutation_lock.acquire(blocking=False):
            raise AppError("index_busy", "Index rebuild is in progress", 409)
        try:
            with SQLiteUnitOfWork(self.database) as uow:
                repository = SQLiteDocumentRepository(uow.connection)
                if (
                    document_id is not None
                    and repository.get(document_id).web_resource_id is not None
                ):
                    raise AppError("web_document", "Refresh web documents from their source")
                result = repository.save(title.strip(), text, tokens, document_id, format, filename)
                activity(
                    uow.connection, "edit" if document_id else "add", {"document_id": result.id}
                )
                return asdict(result)
        finally:
            self.mutation_lock.release()

    def delete(self, document_id: int) -> None:
        if not self.mutation_lock.acquire(blocking=False):
            raise AppError("index_busy", "Index rebuild is in progress", 409)
        try:
            with SQLiteUnitOfWork(self.database) as uow:
                SQLiteDocumentRepository(uow.connection).delete(document_id)
                activity(uow.connection, "delete", {"document_id": document_id})
        finally:
            self.mutation_lock.release()

    def get(self, document_id: int, query: str = "") -> dict:
        with SQLiteUnitOfWork(self.database, False) as uow:
            result = asdict(SQLiteDocumentRepository(uow.connection).get(document_id))
            result["original_url"] = None
            if result["web_resource_id"] is not None:
                row = uow.connection.execute(
                    "SELECT canonical_url FROM web_resources WHERE id=?",
                    (result["web_resource_id"],),
                ).fetchone()
                result["original_url"] = row[0] if row else None
            wanted = {t.term for t in tokenize(query)}
            result["highlights"] = [
                asdict(t.span) for t in tokenize(result["text"]) if t.term in wanted
            ]
            return result

    def list(self, limit: int = 50, offset: int = 0) -> dict:
        with SQLiteUnitOfWork(self.database, False) as uow:
            total = uow.connection.execute("SELECT COUNT(*) FROM content_documents").fetchone()[0]
            ids = uow.connection.execute(
                "SELECT id FROM content_documents ORDER BY id LIMIT ? OFFSET ?", (limit, offset)
            )
            items = [asdict(SQLiteDocumentRepository(uow.connection).get(row[0])) for row in ids]
            return {"items": items, "total": total, "limit": limit, "offset": offset}


class CollectionService:
    """Manage explicit local membership and dynamically resolved web membership."""

    def __init__(self, database: Database):
        self.database = database

    def create(self, name: str, type: str = "mixed") -> dict:
        if not name.strip():
            raise AppError("invalid_name", "Enter a collection name")
        with SQLiteUnitOfWork(self.database) as uow:
            now = utcnow()
            cursor = uow.connection.execute(
                "INSERT INTO collections(name,type_id,created_at,updated_at) VALUES(?,?,?,?)",
                (name.strip(), lookup(uow.connection, "collection_types", type), now, now),
            )
            activity(uow.connection, "add", {"collection_id": cursor.lastrowid})
            return {"id": cursor.lastrowid, "name": name.strip(), "type": type}

    def list(self, limit: int = 50, offset: int = 0) -> dict:
        with SQLiteUnitOfWork(self.database, False) as uow:
            total = uow.connection.execute("SELECT COUNT(*) FROM collections").fetchone()[0]
            rows = uow.connection.execute(
                "SELECT c.id,c.name,t.name AS type FROM collections c JOIN collection_types t ON t.id=c.type_id ORDER BY c.id LIMIT ? OFFSET ?",
                (limit, offset),
            )
            return {
                "items": [dict(row) for row in rows],
                "total": total,
                "limit": limit,
                "offset": offset,
            }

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


class SearchService:
    """Retrieve from positional postings and rank within one consistent read snapshot."""

    def __init__(self, database: Database, settings: Settings):
        self.database, self.settings = database, settings

    def search(self, query: SearchQuery, limit: int = 20, offset: int = 0) -> dict:
        tokens = [t.term for t in tokenize(query.text)]
        if not tokens:
            raise AppError("empty_query", "Enter at least one searchable word", 422)
        if query.source not in {"all", "local", "web"}:
            raise AppError("invalid_scope", "Source must be all, local or web", 422)
        with SQLiteUnitOfWork(self.database, False) as uow:
            c = uow.connection
            scoped: set[int] | None = None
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
                row["id"]: row
                for row in c.execute(
                    f"SELECT id,title,text,token_count FROM content_documents {clause}"
                )
                if scoped is None or row["id"] in scoped
            }
            count = len(documents)
            average = sum(d["token_count"] for d in documents.values()) / count if count else 0
            postings: dict[str, dict[int, set[int]]] = defaultdict(lambda: defaultdict(set))
            for term in set(tokens):
                for row in c.execute(
                    "SELECT p.document_id,p.position FROM search_postings p JOIN search_terms t ON t.id=p.term_id WHERE t.normalized_term=?",
                    (term,),
                ):
                    if row[0] in documents:
                        postings[term][row[0]].add(row[1])
            sets = [set(postings[t]) for t in set(tokens)]
            candidates = (
                set.union(*sets) if query.mode == SearchMode.OR else set.intersection(*sets)
            )
            if query.mode == SearchMode.PHRASE:
                candidates = {
                    doc_id
                    for doc_id in candidates
                    if phrase_matches(tokens, {t: postings[t][doc_id] for t in set(tokens)})
                }
            scores = {
                doc_id: sum(
                    bm25(
                        len(postings[t].get(doc_id, ())),
                        len(postings[t]),
                        count,
                        documents[doc_id]["token_count"],
                        average,
                        self.settings.ranking.k1,
                        self.settings.ranking.b,
                    )
                    for t in sorted(set(tokens))
                )
                for doc_id in candidates
            }
            ranked = sorted(candidates, key=lambda doc_id: (-scores[doc_id], doc_id))
            items = []
            for doc_id in ranked[offset : offset + limit]:
                doc = documents[doc_id]
                excerpt, spans = snippet(
                    doc["text"],
                    tokens,
                    self.settings.ranking.snippet_chars,
                    query.mode == SearchMode.PHRASE,
                )
                items.append(
                    asdict(SearchResult(doc_id, doc["title"], scores[doc_id], excerpt, spans))
                )
            context = [
                {
                    "id": doc_id,
                    "title": documents[doc_id]["title"],
                    "text": documents[doc_id]["text"],
                    "score": scores[doc_id],
                }
                for doc_id in ranked[: self.settings.llm.top_k]
            ]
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
        return {
            "items": items,
            "total": len(ranked),
            "limit": limit,
            "offset": offset,
            "_context": context,
        }


class IndexService:
    """Rebuild under an exclusive mutation lock while WAL readers keep old snapshots."""

    def __init__(self, database: Database, mutation_lock: Lock):
        self.database, self.mutation_lock = database, mutation_lock

    def rebuild(self) -> None:
        with self.mutation_lock, SQLiteUnitOfWork(self.database) as uow:
            rows = uow.connection.execute("SELECT id,text FROM content_documents").fetchall()
            prepared = [(row["id"], tokenize(row["text"])) for row in rows]
            uow.connection.execute("DELETE FROM search_postings")
            repository = SQLiteDocumentRepository(uow.connection)
            for document_id, tokens in prepared:
                repository.index(document_id, tokens)
                uow.connection.execute(
                    "UPDATE content_documents SET token_count=? WHERE id=?",
                    (len(tokens), document_id),
                )
            activity(uow.connection, "rebuild", {"documents": len(rows)})
