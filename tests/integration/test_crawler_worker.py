import asyncio
from threading import Lock

import pytest

from search_engine.application.operations import OperationService
from search_engine.application.web import WebResourceService
from search_engine.application.worker import MaintenanceWorker
from search_engine.domain.models import AppError
from search_engine.infrastructure.crawler import Crawler, FetchedPage, canonical_url, in_scope
from search_engine.infrastructure.operation_store import SQLiteOperationStore
from search_engine.infrastructure.web_store import SQLiteWebResourceStore


class Fetcher:
    async def fetch(self, url, root=None, policy=None):
        if url.endswith("robots.txt"):
            return FetchedPage(url, url, 200, text="User-agent: *\nAllow: /")
        return FetchedPage(url, url, 200, title="Example", text="crawler evidence", links=[])


def test_url_rules():
    assert canonical_url("https://EXAMPLE.com:443/a?B=2#x") == "https://example.com/a?B=2"
    for url in ["http://example.com", "https://u:p@example.com", "https://example.com:123"]:
        with pytest.raises(AppError):
            canonical_url(url)
    assert not in_scope("https://example.com/abc", "https://example.com/a")
    assert in_scope("https://example.com/a/b", "https://example.com/a")


def test_refresh_membership_and_rebuild(services):
    _docs, search, collections, index, db = services
    operations = OperationService(SQLiteOperationStore(db))
    web = WebResourceService(SQLiteWebResourceStore(db))
    resource = web.add("https://example.com/docs/", "section")
    group = collections.create("Web", "web")
    web.membership(group["id"], resource["id"])
    worker = MaintenanceWorker(operations, web, Crawler(Fetcher()), index, search, Lock())
    operation = operations.enqueue("refresh", {"resource_id": resource["id"]})
    assert asyncio.run(worker.step())
    row = operations.list()["items"][0]
    assert row["id"] == operation["operation_id"] and row["status"] == "completed"
    members = collections.members(group["id"])
    assert len(members) == 1
    page = next(r for r in web.list()["items"] if r["type"] == "page")
    web.membership(group["id"], page["id"], True)
    assert collections.members(group["id"]) == []
    web.membership(group["id"], page["id"])
    assert collections.members(group["id"]) == members
    operations.enqueue("rebuild", {})
    asyncio.run(worker.step())
    assert operations.list()["items"][0]["status"] == "completed"


def test_cancel_prevents_publication(services):
    *_, db = services
    operations = OperationService(SQLiteOperationStore(db))
    web = WebResourceService(SQLiteWebResourceStore(db))
    worker = MaintenanceWorker(operations, web, None, None, None, Lock())
    operation = operations.enqueue("rebuild", {})
    operations.claim()
    operations.cancel(operation["operation_id"])

    def forbidden(connection):
        raise AssertionError("Cancelled operation must not publish")

    worker.finish(operation["operation_id"], forbidden)
    assert operations.list()["items"][0]["status"] == "cancelled"


def test_cancel_after_crawl_marks_resource_attempt_finished(services):
    *_, db = services
    operations = OperationService(SQLiteOperationStore(db))
    web = WebResourceService(SQLiteWebResourceStore(db))
    source = web.add("https://example.com/page", "page")
    operation = operations.enqueue("refresh", {"resource_id": source["id"]})

    class CancelAfterCrawl:
        async def crawl(self, *args):
            operations.cancel(operation["operation_id"])
            return {"pages": [], "errors": [], "limit_reached": False}

    worker = MaintenanceWorker(operations, web, CancelAfterCrawl(), None, None, Lock())
    asyncio.run(worker.step())
    assert operations.get(operation["operation_id"])["status"] == "cancelled"
    assert web.get(source["id"])["status"] == "failed"


def test_resource_cleanup_rolls_back_with_operation(services, monkeypatch):
    *_, db = services
    operations = OperationService(SQLiteOperationStore(db))
    store = SQLiteWebResourceStore(db)
    web = WebResourceService(store)
    source = web.add("https://example.com/page", "page")
    operation = operations.enqueue("refresh", {"resource_id": source["id"]})

    class CancelAfterCrawl:
        async def crawl(self, *args):
            monkeypatch.setattr(store, "set_status_in_transaction", fail_cleanup)
            operations.cancel(operation["operation_id"])
            return {"pages": [], "errors": [], "limit_reached": False}

    def fail_cleanup(*args):
        raise RuntimeError("Injected cleanup failure")

    worker = MaintenanceWorker(operations, web, CancelAfterCrawl(), None, None, Lock())
    with pytest.raises(RuntimeError, match="cleanup failure"):
        asyncio.run(worker.step())
    assert operations.get(operation["operation_id"])["status"] == "cancelling"
    assert web.get(source["id"])["status"] == "running"


def test_worker_survives_unexpected_step_failure(services):
    operations = OperationService(SQLiteOperationStore(services[-1]))
    worker = MaintenanceWorker(operations, None, None, None, None, Lock(), poll_seconds=0)
    calls = 0

    async def flaky_step():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("Injected step failure")
        worker.stopping = True
        return False

    worker.step = flaky_step
    asyncio.run(worker.run())
    assert calls == 2


def test_live_refresh_then_search(services):
    _, search, _, index, db = services
    operations = OperationService(SQLiteOperationStore(db))
    web = WebResourceService(SQLiteWebResourceStore(db))
    source = web.add("https://example.com/", "website")
    worker = MaintenanceWorker(operations, web, Crawler(Fetcher()), index, search, Lock())
    operations.enqueue(
        "live_search",
        {
            "resource_ids": [source["id"]],
            "search": {
                "query": "evidence",
                "mode": "or",
                "source": "web",
                "collections": [],
                "limit": 20,
                "offset": 0,
            },
        },
    )
    asyncio.run(worker.step())
    import json

    result = json.loads(operations.list()["items"][0]["result_json"])
    assert result["total"] == 1


def test_temporary_failure_preserves_snapshot(services):
    _, search, _, index, db = services
    operations = OperationService(SQLiteOperationStore(db))
    web = WebResourceService(SQLiteWebResourceStore(db))
    source = web.add("https://example.com/", "website")
    worker = MaintenanceWorker(operations, web, Crawler(Fetcher()), index, search, Lock())
    operations.enqueue("refresh", {"resource_id": source["id"]})
    asyncio.run(worker.step())

    class FailingFetcher:
        async def fetch(self, *args):
            raise AppError("timeout", "Simulated timeout")

    worker.crawler = Crawler(FailingFetcher())
    operations.enqueue("refresh", {"resource_id": source["id"]})
    asyncio.run(worker.step())
    assert operations.list()["items"][0]["status"] == "failed"
    assert web.get(source["id"])["status"] == "failed"
    from search_engine.domain.models import SearchQuery

    assert search.search(SearchQuery("evidence"))["total"] == 1


def test_robots_denial_stops_downloads():
    class Disallowed:
        def __init__(self):
            self.urls = []

        async def fetch(self, url, root=None, policy=None):
            self.urls.append(url)
            return FetchedPage(url, url, 200, text="User-agent: *\nDisallow: /")

    fetcher = Disallowed()
    with pytest.raises(AppError):
        asyncio.run(Crawler(fetcher).crawl("https://example.com/", True, lambda: False))
    assert fetcher.urls == ["https://example.com/robots.txt"]


def test_404_removes_content_retains_resource(services):
    _, search, _, index, db = services
    operations = OperationService(SQLiteOperationStore(db))
    web = WebResourceService(SQLiteWebResourceStore(db))
    source = web.add("https://example.com/", "website")
    worker = MaintenanceWorker(operations, web, Crawler(Fetcher()), index, search, Lock())
    operations.enqueue("refresh", {"resource_id": source["id"]})
    asyncio.run(worker.step())

    class Gone(Fetcher):
        async def fetch(self, url, root=None, policy=None):
            if url.endswith("robots.txt"):
                return await super().fetch(url, root)
            return FetchedPage(url, url, 410)

    worker.crawler = Crawler(Gone())
    operations.enqueue("refresh", {"resource_id": source["id"]})
    asyncio.run(worker.step())
    from search_engine.domain.models import SearchQuery

    assert search.search(SearchQuery("evidence"))["total"] == 0
    assert any(row["type"] == "page" for row in web.list()["items"])


def test_bulk_website_failure_rolls_back_same_host(services):
    _, search, _, index, db = services
    operations = OperationService(SQLiteOperationStore(db))
    web = WebResourceService(SQLiteWebResourceStore(db))
    first = web.add("https://example.com/a/", "section")
    second = web.add("https://example.com/b/", "section")

    class BrokenSecond(Fetcher):
        async def fetch(self, url, root=None, policy=None):
            if "/b/" in url:
                raise AppError("network_failure", "Simulated failure")
            return await super().fetch(url, root)

    worker = MaintenanceWorker(operations, web, Crawler(BrokenSecond()), index, search, Lock())
    operations.enqueue("refresh", {"resource_ids": [first["id"], second["id"]]})
    asyncio.run(worker.step())
    from search_engine.domain.models import SearchQuery

    assert search.search(SearchQuery("evidence"))["total"] == 0


def test_independent_direct_descendant_survives_parent_removal(services):
    _, search, collections, index, db = services
    operations = OperationService(SQLiteOperationStore(db))
    web = WebResourceService(SQLiteWebResourceStore(db))
    root = web.add("https://example.com/", "website")
    worker = MaintenanceWorker(operations, web, Crawler(Fetcher()), index, search, Lock())
    operations.enqueue("refresh", {"resource_id": root["id"]})
    asyncio.run(worker.step())
    page = next(row for row in web.list()["items"] if row["type"] == "page")
    group = collections.create("Group", "web")
    web.membership(group["id"], root["id"])
    web.membership(group["id"], page["id"])
    web.membership(group["id"], root["id"], True)
    assert len(collections.members(group["id"])) == 1


def test_redirect_reuses_document_identity_and_collection(services):
    docs, search, collections, index, db = services
    operations = OperationService(SQLiteOperationStore(db))
    web = WebResourceService(SQLiteWebResourceStore(db))
    source = web.add("https://example.com/old", "page")
    group = collections.create("Page", "web")
    web.membership(group["id"], source["id"])
    worker = MaintenanceWorker(operations, web, Crawler(Fetcher()), index, search, Lock())
    operations.enqueue("refresh", {"resource_id": source["id"]})
    asyncio.run(worker.step())
    original = collections.members(group["id"])

    class Redirect(Fetcher):
        async def fetch(self, url, root=None, policy=None):
            if url.endswith("robots.txt"):
                return await super().fetch(url, root, policy)
            return FetchedPage(
                url,
                "https://example.com/new",
                200,
                title="New",
                text="new evidence",
                redirects=[{"from": url, "to": "https://example.com/new", "status": 301}],
            )

    worker.crawler = Crawler(Redirect())
    operations.enqueue("refresh", {"resource_id": source["id"]})
    asyncio.run(worker.step())
    assert collections.members(group["id"]) == original
    assert docs.list()["total"] == 1
    assert web.add("https://example.com/old", "page")["canonical_url"] == "https://example.com/new"
