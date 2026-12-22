"""One FIFO maintenance worker; final state and content publish share a transaction."""

import asyncio
import json

from search_engine.domain.models import AppError, SearchMode, SearchQuery
from search_engine.domain.text import tokenize
from search_engine.infrastructure.database import SQLiteUnitOfWork, utcnow
from search_engine.infrastructure.repositories import SQLiteDocumentRepository, activity, lookup


class MaintenanceWorker:
    def __init__(self, operations, web, crawler, index, search, mutation_lock, poll_seconds=1):
        self.operations, self.web, self.crawler = operations, web, crawler
        self.index, self.search, self.mutation_lock = index, search, mutation_lock
        self.poll_seconds = poll_seconds
        self.stopping = False
        self.answers = None

    def cancelled(self, operation_id):
        with SQLiteUnitOfWork(self.operations.database, False) as uow:
            row = uow.connection.execute(
                "SELECT s.name FROM history_operations o JOIN history_operation_statuses s ON s.id=o.status_id WHERE o.id=?",
                (operation_id,),
            ).fetchone()
            return self.stopping or not row or row[0] == "cancelling"

    def finish(self, operation_id, callback=None, error=None):
        with SQLiteUnitOfWork(self.operations.database) as uow:
            c = uow.connection
            row = c.execute(
                "SELECT s.name FROM history_operations o JOIN history_operation_statuses s ON s.id=o.status_id WHERE o.id=?",
                (operation_id,),
            ).fetchone()
            cancelled = self.stopping or row[0] == "cancelling"
            status = "cancelled" if cancelled else "failed" if error else "completed"
            result = callback(c) if callback and not cancelled and not error else {}
            c.execute(
                "UPDATE history_operations SET status_id=?,progress=?,result_json=?,report_json=?,finished_at=? WHERE id=?",
                (
                    lookup(c, "history_operation_statuses", status),
                    1 if status == "completed" else 0,
                    json.dumps(result),
                    json.dumps({"error": error} if error else {}),
                    utcnow(),
                    operation_id,
                ),
            )
            activity(c, "refresh", {"operation_id": operation_id, "status": status}, operation_id)

    def rebuild(self, operation_id):
        with self.mutation_lock:
            with SQLiteUnitOfWork(self.operations.database, False) as uow:
                prepared = [
                    (row["id"], tokenize(row["text"]))
                    for row in uow.connection.execute("SELECT id,text FROM content_documents")
                ]

            def publish(c):
                c.execute("DELETE FROM search_postings")
                for document_id, tokens in prepared:
                    SQLiteDocumentRepository(c).index(document_id, tokens)
                    c.execute(
                        "UPDATE content_documents SET token_count=? WHERE id=?",
                        (len(tokens), document_id),
                    )
                return {"documents": len(prepared)}

            self.finish(operation_id, publish)

    async def step(self):
        operation = await asyncio.to_thread(self.operations.claim)
        if not operation:
            return False
        operation_id = operation["id"]
        try:
            parameters = json.loads(operation["parameters_json"])
            if operation["type"] == "rebuild":
                await asyncio.to_thread(self.rebuild, operation_id)
            elif operation["type"] == "live_search":
                reports = await self.refresh_sources(operation_id, parameters["resource_ids"])
                value = parameters["search"]
                result = await asyncio.to_thread(
                    self.search.search,
                    SearchQuery(
                        value["query"],
                        SearchMode(value["mode"]),
                        value["source"],
                        tuple(value["collections"]),
                    ),
                    value["limit"],
                    value["offset"],
                )
                context = result.pop("_context", [])
                if self.answers is not None:
                    result["answer"] = await self.answers.generate(
                        value["query"], context, value.get("generate_answer", False)
                    )
                else:
                    result["answer"] = {"status": "disabled", "text": "", "sources": []}
                result["refresh_reports"] = reports
                await asyncio.to_thread(self.finish, operation_id, lambda c: result)
            elif operation["type"] == "refresh" and "resource_ids" in parameters:
                reports = await self.refresh_sources(operation_id, parameters["resource_ids"])
                await asyncio.to_thread(self.finish, operation_id, lambda c: {"websites": reports})
            elif operation["type"] in {"crawl", "refresh"}:
                resource = await asyncio.to_thread(self.web.get, parameters["resource_id"])
                await asyncio.to_thread(self.web.set_status, resource["id"], "running")
                staged = await self.crawler.crawl(
                    resource["canonical_url"],
                    resource["type"] != "page",
                    lambda: self.cancelled(operation_id),
                )
                await asyncio.to_thread(
                    self.finish, operation_id, lambda c: self.web.publish(c, resource["id"], staged)
                )
            else:
                raise AppError("unsupported_operation", "Operation handler unavailable")
        except Exception as exc:  # noqa: BLE001 - one failed job must not kill the worker
            if operation["type"] in {"crawl", "refresh"} and "resource_id" in parameters:
                await asyncio.to_thread(self.web.set_status, parameters["resource_id"], "failed")
            await asyncio.to_thread(
                self.finish,
                operation_id,
                error=exc.code if isinstance(exc, AppError) else type(exc).__name__,
            )
        return True

    async def run(self):
        await asyncio.to_thread(self.operations.recover)
        while not self.stopping:
            if not await self.step():
                await asyncio.sleep(self.poll_seconds)

    async def refresh_sources(self, operation_id, resource_ids):
        from urllib.parse import urlsplit

        groups: dict[str | None, list[dict]] = {}
        for resource_id in resource_ids:
            resource = await asyncio.to_thread(self.web.get, resource_id)
            groups.setdefault(urlsplit(resource["canonical_url"]).hostname, []).append(resource)
        reports = []
        for hostname, resources in groups.items():
            if self.cancelled(operation_id):
                break
            staged_sources = []
            try:
                for resource in resources:
                    staged = await self.crawler.crawl(
                        resource["canonical_url"],
                        resource["type"] != "page",
                        lambda: self.cancelled(operation_id),
                    )
                    staged_sources.append((resource["id"], staged))

                def commit_website(staged_sources=staged_sources):
                    with SQLiteUnitOfWork(self.operations.database) as uow:
                        status = uow.connection.execute(
                            "SELECT s.name FROM history_operations o JOIN history_operation_statuses s ON s.id=o.status_id WHERE o.id=?",
                            (operation_id,),
                        ).fetchone()[0]
                        if status == "cancelling" or self.stopping:
                            raise AppError("cancelled", "Operation cancelled")
                        return [
                            self.web.publish(uow.connection, source_id, snapshot)
                            for source_id, snapshot in staged_sources
                        ]

                reports.append(
                    {"hostname": hostname, "sources": await asyncio.to_thread(commit_website)}
                )
            except AppError as exc:
                reports.append({"hostname": hostname, "error": exc.code})
        return reports
