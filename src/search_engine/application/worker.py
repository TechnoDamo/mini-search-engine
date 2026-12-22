"""One FIFO maintenance worker; final state and content publish share a transaction.

MaintenanceWorker polls the operation queue, dispatches by operation type
(rebuild, crawl, refresh, live_search), and handles transactional publication
with cancellation checks. A single failed operation is logged and skipped;
the worker continues polling.
"""

import asyncio
import json
import logging

from search_engine.domain.models import AppError, SearchMode, SearchQuery, SourceScope
from search_engine.domain.text import tokenize


class MaintenanceWorker:
    def __init__(self, operations, web, crawler, index, search, mutation_lock, poll_seconds=1):
        self.operations, self.web, self.crawler = operations, web, crawler
        self.index, self.search, self.mutation_lock = index, search, mutation_lock
        self.poll_seconds = poll_seconds
        self.stopping = False
        self.answers = None

    def cancelled(self, operation_id):
        return self.stopping or self.operations.get(operation_id)["status"] == "cancelling"

    def finish(self, operation_id, callback=None, error=None, cleanup=None):
        return self.operations.complete(operation_id, callback, error, self.stopping, cleanup)

    def rebuild(self, operation_id):
        with self.mutation_lock:
            prepared = [
                (document_id, tokenize(text))
                for document_id, text in self.index.repository.documents()
            ]
            self.finish(
                operation_id,
                lambda transaction: self.index.repository.replace_in_transaction(
                    transaction, prepared
                ),
            )

    def finish_resource(self, operation_id, resource_id, callback=None, error=None):
        def cleanup(transaction, status):
            if status != "completed":
                self.web.set_status_in_transaction(transaction, resource_id, "failed")

        return self.finish(operation_id, callback, error, cleanup)

    async def step(self):
        operation = await asyncio.to_thread(self.operations.claim)
        if not operation:
            return False
        operation_id = operation["id"]
        parameters = {}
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
                        SourceScope(value["source"]),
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
                    self.finish_resource,
                    operation_id,
                    resource["id"],
                    lambda c: self.web.publish(c, resource["id"], staged),
                )
            else:
                raise AppError("unsupported_operation", "Operation handler unavailable")
        except Exception as exc:  # noqa: BLE001 - one failed job must not kill the worker
            logging.getLogger(__name__).warning(
                "Operation %s failed (%s)", operation_id, type(exc).__name__
            )
            error = exc.code if isinstance(exc, AppError) else type(exc).__name__
            if operation["type"] in {"crawl", "refresh"} and "resource_id" in parameters:
                await asyncio.to_thread(
                    self.finish_resource, operation_id, parameters["resource_id"], error=error
                )
            else:
                await asyncio.to_thread(self.finish, operation_id, error=error)
        return True

    async def run(self):
        await asyncio.to_thread(self.operations.recover)
        while not self.stopping:
            try:
                worked = await self.step()
            except Exception:
                logging.getLogger(__name__).exception("Maintenance step could not finish")
                worked = False
            if not worked:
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
                    return self.operations.publish_running(
                        operation_id,
                        lambda transaction: [
                            self.web.publish(transaction, source_id, snapshot)
                            for source_id, snapshot in staged_sources
                        ],
                        self.stopping,
                    )

                reports.append(
                    {"hostname": hostname, "sources": await asyncio.to_thread(commit_website)}
                )
            except AppError as exc:
                reports.append({"hostname": hostname, "error": exc.code})
        return reports
