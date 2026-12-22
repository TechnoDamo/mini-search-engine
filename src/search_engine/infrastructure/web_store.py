"""Web hierarchy and transactional publication of staged website snapshots.

SQLiteWebResourceStore creates web resource entries with parent-child
relationships (website → section → page), manages explicit and exclusion-based
collection membership, and atomically publishes crawled pages into documents
and postings within the caller's operation transaction.
"""

from dataclasses import asdict
from urllib.parse import urlsplit, urlunsplit

from search_engine.domain.models import AppError, IndexingStatus, WebResource, WebResourceType
from search_engine.domain.text import tokenize
from search_engine.infrastructure.crawler import canonical_url
from search_engine.infrastructure.database import Database, SQLiteUnitOfWork, utcnow
from search_engine.infrastructure.repositories import (
    SQLiteDocumentRepository,
    activity,
    effective_documents,
    lookup,
)


def ensure_resource(c, url: str, kind: str, full: bool = False) -> int:
    url = canonical_url(url)
    type_id = lookup(c, "web_resource_types", kind)
    if kind == "page":
        alias = c.execute(
            "SELECT resource_id FROM web_url_aliases WHERE alias_url=?", (url,)
        ).fetchone()
        if alias:
            return int(alias[0])
    existing = c.execute(
        "SELECT id FROM web_resources WHERE canonical_url=? AND type_id=?", (url, type_id)
    ).fetchone()
    if existing:
        if full:
            c.execute(
                "UPDATE web_resources SET coverage_id=? WHERE id=?",
                (lookup(c, "web_coverage_types", "full"), existing[0]),
            )
        return int(existing[0])
    parsed = urlsplit(url)
    parent = None
    if kind != "website":
        root = urlunsplit(("https", parsed.netloc, "/", "", ""))
        parent = ensure_resource(c, root, "website")
        parts = parsed.path.strip("/").split("/")
        for index in range(1, len(parts)):
            section = urlunsplit(
                ("https", parsed.netloc, "/" + "/".join(parts[:index]) + "/", "", "")
            )
            parent = ensure_resource(c, section, "section")
    if kind == "page":
        section = c.execute(
            "SELECT id FROM web_resources WHERE canonical_url=? AND type_id=?",
            (url, lookup(c, "web_resource_types", "section")),
        ).fetchone()
        if section:
            parent = section[0]
    now = utcnow()
    cursor = c.execute(
        "INSERT INTO web_resources(parent_id,type_id,canonical_url,name,coverage_id,indexing_status_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            parent,
            type_id,
            url,
            url,
            lookup(c, "web_coverage_types", "full" if full else "partial"),
            lookup(c, "web_indexing_statuses", "not_indexed"),
            now,
            now,
        ),
    )
    resource_id = int(cursor.lastrowid)
    if kind == "section":
        c.execute(
            "UPDATE web_resources SET parent_id=? WHERE canonical_url=? AND type_id=?",
            (resource_id, url, lookup(c, "web_resource_types", "page")),
        )
    return resource_id


class SQLiteWebResourceStore:
    """Own hierarchy and explicit/excluded collection membership without materialization."""

    def __init__(self, database: Database):
        self.database = database

    def add(self, url: str, kind: str = "page") -> dict:
        if kind not in {"website", "section", "page"}:
            raise AppError("invalid_type", "Choose website, section or page")
        with SQLiteUnitOfWork(self.database) as uow:
            resource_id = ensure_resource(uow.connection, url, kind, True)
            activity(uow.connection, "add", {"resource_id": resource_id})
        return self.get(resource_id)

    def get(self, resource_id: int) -> dict:
        with SQLiteUnitOfWork(self.database, False) as uow:
            row = uow.connection.execute(
                "SELECT w.*,t.name AS type,s.name AS status FROM web_resources w JOIN web_resource_types t ON t.id=w.type_id JOIN web_indexing_statuses s ON s.id=w.indexing_status_id WHERE w.id=?",
                (resource_id,),
            ).fetchone()
            if not row:
                raise AppError("not_found", "Web resource not found", 404)
            result = dict(row)
            result.update(
                asdict(
                    WebResource(
                        row["id"],
                        row["canonical_url"],
                        WebResourceType(row["type"]),
                        row["parent_id"],
                    )
                )
            )
            result["status"] = IndexingStatus(row["status"])
            return result

    def list(self, limit: int = 50, offset: int = 0) -> dict:
        with SQLiteUnitOfWork(self.database, False) as uow:
            ids = uow.connection.execute(
                "SELECT id FROM web_resources ORDER BY id LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
            total = uow.connection.execute("SELECT COUNT(*) FROM web_resources").fetchone()[0]
        return {
            "items": [self.get(row[0]) for row in ids],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    def membership(self, collection_id: int, resource_id: int, remove: bool = False) -> None:
        resource = self.get(resource_id)
        with SQLiteUnitOfWork(self.database) as uow:
            c = uow.connection
            effective_documents(c, collection_id)
            if remove:
                was_direct = c.execute(
                    "SELECT 1 FROM collection_web_resources WHERE collection_id=? AND resource_id=?",
                    (collection_id, resource_id),
                ).fetchone()
                c.execute(
                    "DELETE FROM collection_web_resources WHERE collection_id=? AND resource_id=?",
                    (collection_id, resource_id),
                )
                if not was_direct or resource["type"] == "page":
                    c.execute(
                        "INSERT OR IGNORE INTO collection_web_exclusions VALUES(?,?)",
                        (collection_id, resource_id),
                    )
            else:
                ancestors = c.execute(
                    "WITH RECURSIVE a(id,parent_id) AS (SELECT id,parent_id FROM web_resources WHERE id=? UNION ALL SELECT w.id,w.parent_id FROM web_resources w JOIN a ON a.parent_id=w.id) SELECT id FROM a",
                    (resource_id,),
                ).fetchall()
                excluded = {
                    row[0]
                    for row in c.execute(
                        "SELECT resource_id FROM collection_web_exclusions WHERE collection_id=?",
                        (collection_id,),
                    )
                }
                if any(row[0] in excluded and row[0] != resource_id for row in ancestors):
                    raise AppError("excluded_ancestor", "Re-add the excluded ancestor first", 409)
                c.execute(
                    "DELETE FROM collection_web_exclusions WHERE collection_id=? AND resource_id=?",
                    (collection_id, resource_id),
                )
                c.execute(
                    "INSERT OR IGNORE INTO collection_web_resources VALUES(?,?)",
                    (collection_id, resource_id),
                )
            activity(
                c,
                "membership",
                {"collection_id": collection_id, "resource_id": resource_id, "remove": remove},
            )

    def delete(self, resource_id: int) -> None:
        self.get(resource_id)
        with SQLiteUnitOfWork(self.database) as uow:
            uow.connection.execute("DELETE FROM web_resources WHERE id=?", (resource_id,))
            activity(uow.connection, "delete", {"resource_id": resource_id})

    def publish(self, c, resource_id: int, staged: dict) -> dict:
        """Apply all successful pages in the caller's operation-commit transaction."""
        repository = SQLiteDocumentRepository(c)
        counts = {
            "updated": 0,
            "removed": 0,
            "failed": len(staged["errors"]),
            "limit_reached": staged["limit_reached"],
            "errors": staged["errors"],
            "redirects": [],
        }
        for page in staged["pages"]:
            page_id = ensure_resource(c, page.url, "page", True)
            row = c.execute(
                "SELECT id FROM content_documents WHERE web_resource_id=?", (page_id,)
            ).fetchone()
            if page.requested_url != page.url:
                old = c.execute(
                    "SELECT id FROM web_resources WHERE canonical_url=? AND type_id=?",
                    (page.requested_url, lookup(c, "web_resource_types", "page")),
                ).fetchone()
                if old and old[0] != page_id:
                    old_document = c.execute(
                        "SELECT id FROM content_documents WHERE web_resource_id=?", (old[0],)
                    ).fetchone()
                    if old_document:
                        if row:
                            repository.delete(old_document[0])
                        else:
                            c.execute(
                                "UPDATE content_documents SET web_resource_id=? WHERE id=?",
                                (page_id, old_document[0]),
                            )
                            row = old_document
                    for table in ("collection_web_resources", "collection_web_exclusions"):
                        c.execute(
                            f"INSERT OR IGNORE INTO {table}(collection_id,resource_id) SELECT collection_id,? FROM {table} WHERE resource_id=?",
                            (page_id, old[0]),
                        )
                        c.execute(f"DELETE FROM {table} WHERE resource_id=?", (old[0],))

            if page.status == 200:
                repository.save(
                    page.title or page.url,
                    page.text,
                    tokenize(page.text),
                    row[0] if row else None,
                    "HTML",
                    resource_id=page_id,
                )
                c.execute(
                    "UPDATE web_resources SET indexing_status_id=?,last_indexed_at=?,updated_at=? WHERE id=?",
                    (lookup(c, "web_indexing_statuses", "completed"), utcnow(), utcnow(), page_id),
                )
                counts["updated"] += 1
                for alias in [page.requested_url] + [hop["from"] for hop in page.redirects]:
                    c.execute(
                        "INSERT INTO web_url_aliases(alias_url,resource_id) VALUES(?,?) ON CONFLICT(alias_url) DO UPDATE SET resource_id=excluded.resource_id",
                        (alias, page_id),
                    )
            elif page.status in (404, 410):
                if row:
                    repository.delete(row[0])
                    counts["removed"] += 1
            else:
                counts["failed"] += 1
            counts["redirects"].extend(page.redirects)
        c.execute(
            "UPDATE web_resources SET indexing_status_id=?,last_indexed_at=?,updated_at=? WHERE id=?",
            (lookup(c, "web_indexing_statuses", "completed"), utcnow(), utcnow(), resource_id),
        )
        return counts

    def set_status(self, resource_id: int, status: str) -> None:
        with SQLiteUnitOfWork(self.database) as uow:
            self.set_status_in_transaction(uow.connection, resource_id, status)

    def set_status_in_transaction(self, c, resource_id: int, status: str) -> None:
        c.execute(
            "UPDATE web_resources SET indexing_status_id=?,updated_at=? WHERE id=?",
            (lookup(c, "web_indexing_statuses", status), utcnow(), resource_id),
        )

    def selected(self, collections=None, resource_ids=None):
        with SQLiteUnitOfWork(self.database, False) as uow:
            c = uow.connection
            selected = set(resource_ids or [])
            if collections:
                for collection_id in collections:
                    effective_documents(c, collection_id)
                    selected.update(
                        row[0]
                        for row in c.execute(
                            "SELECT resource_id FROM collection_web_resources WHERE collection_id=?",
                            (collection_id,),
                        )
                    )
            elif not resource_ids:
                selected.update(
                    row[0]
                    for row in c.execute(
                        "SELECT w.id FROM web_resources w JOIN web_coverage_types t ON t.id=w.coverage_id WHERE t.name='full'"
                    )
                )
            result = []
            for resource_id in selected:
                row = c.execute(
                    "SELECT id FROM web_resources WHERE id=?", (resource_id,)
                ).fetchone()
                if not row:
                    raise AppError("not_found", "Web resource not found", 404)
                ancestors = {
                    row[0]
                    for row in c.execute(
                        "WITH RECURSIVE a(id,parent_id) AS (SELECT id,parent_id FROM web_resources WHERE id=? UNION ALL SELECT w.id,w.parent_id FROM web_resources w JOIN a ON a.parent_id=w.id) SELECT id FROM a WHERE id<>?",
                        (resource_id, resource_id),
                    )
                }
                if not ancestors.intersection(selected):
                    result.append(resource_id)
            return sorted(result)
