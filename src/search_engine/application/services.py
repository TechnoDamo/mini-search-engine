"""Core use cases depend on repository contracts and domain algorithms.

Contains DocumentService (atomic add/edit/delete with mutation-lock protection),
CollectionService (local and web membership management), SearchService
(consistent-read search with BM25 ranking and snippet extraction), and
IndexService (full positional-index rebuild outside the read path).
"""

from builtins import list as builtin_list
from dataclasses import asdict
from threading import Lock

from search_engine.application.contracts import (
    CollectionStore,
    DocumentStore,
    IndexStore,
    SearchStore,
)
from search_engine.config import Settings
from search_engine.domain.models import AppError, SearchMode, SearchQuery, SearchResult
from search_engine.domain.text import bm25, phrase_matches, snippet, tokenize


class DocumentService:
    """Commit text, index and activity together; reject mutations during rebuild."""

    def __init__(self, repository: DocumentStore, mutation_lock: Lock):
        self.repository, self.mutation_lock = repository, mutation_lock

    def save(
        self,
        title: str,
        text: str,
        document_id: int | None = None,
        format: str = "TXT",
        filename: str | None = None,
    ) -> dict:
        if not title.strip():
            raise AppError("invalid_title")
        if format == "HTML":
            raise AppError("invalid_format", "HTML is reserved for acquired web pages")
        try:
            text.encode("utf-8")
            title.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise AppError("invalid_text", "Document text must be valid Unicode", 422) from exc
        tokens = tokenize(text)
        if not self.mutation_lock.acquire(blocking=False):
            raise AppError("index_busy", "Index rebuild is in progress", 409)
        try:
            return self.repository.save(title.strip(), text, tokens, document_id, format, filename)
        finally:
            self.mutation_lock.release()

    def delete(self, document_id: int) -> None:
        if not self.mutation_lock.acquire(blocking=False):
            raise AppError("index_busy", "Index rebuild is in progress", 409)
        try:
            self.repository.delete(document_id)
        finally:
            self.mutation_lock.release()

    def get(self, document_id: int, query: str = "") -> dict:
        result = self.repository.get(document_id)
        wanted = {t.term for t in tokenize(query)}
        result["highlights"] = [
            asdict(t.span) for t in tokenize(result["text"]) if t.term in wanted
        ]
        return result

    def list(self, limit: int = 50, offset: int = 0) -> dict:
        return self.repository.list(limit, offset)


class CollectionService:
    """Shared collection use cases using an injected membership repository."""

    def __init__(self, repository: CollectionStore):
        self.repository = repository

    def create(self, name: str, type: str = "mixed") -> dict:
        if not name.strip():
            raise AppError("invalid_name")
        return self.repository.create(name.strip(), type)

    def update(self, collection_id: int, name: str, type: str) -> dict:
        if not name.strip():
            raise AppError("invalid_name")
        return self.repository.update(collection_id, name.strip(), type)

    def list(self, limit: int = 50, offset: int = 0) -> dict:
        return self.repository.list(limit, offset)

    def members(self, collection_id: int) -> builtin_list[int]:
        return self.repository.members(collection_id)

    def document(self, collection_id: int, document_id: int, remove: bool = False) -> None:
        self.repository.document(collection_id, document_id, remove)

    def impact(self, collection_id: int) -> dict:
        return self.repository.impact(collection_id)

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
        self.repository.delete(collection_id, exclusive, shared, confirm)


class SearchService:
    """Retrieve from positional postings and rank within one consistent read snapshot."""

    def __init__(self, repository: SearchStore, settings: Settings):
        self.repository, self.settings = repository, settings

    def search(self, query: SearchQuery, limit: int = 20, offset: int = 0) -> dict:
        tokens = [t.term for t in tokenize(query.text)]
        if not tokens:
            raise AppError("empty_query", "Enter at least one searchable word", 422)
        if query.source not in {"all", "local", "web"}:
            raise AppError("invalid_scope", "Source must be all, local or web", 422)
        with self.repository.snapshot(query, tokens) as snapshot:
            documents, postings, count, average = snapshot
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
        self.repository.record_search(query)
        return {
            "items": items,
            "total": len(ranked),
            "limit": limit,
            "offset": offset,
            "_context": context,
        }


class IndexService:
    """Prepare outside the write transaction and atomically replace postings."""

    def __init__(self, repository: IndexStore, mutation_lock: Lock):
        self.repository, self.mutation_lock = repository, mutation_lock

    def rebuild(self) -> None:
        with self.mutation_lock:
            prepared = [
                (document_id, tokenize(text)) for document_id, text in self.repository.documents()
            ]
            self.repository.replace(prepared)
