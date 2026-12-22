"""Manual constructor injection for the single local application process.

build_services creates one complete dependency graph: adapters (SQLite stores,
crawler, LLM provider) are injected into application services (documents,
collections, search, index, operations, web, worker). The returned Services
dataclass is shared by all HTTP requests.
"""

import logging
from dataclasses import dataclass
from threading import Lock

from search_engine.application.activity import ActivityService
from search_engine.application.answers import AnswerGenerationService
from search_engine.application.operations import OperationService
from search_engine.application.services import (
    CollectionService,
    DocumentService,
    IndexService,
    SearchService,
)
from search_engine.application.web import WebResourceService
from search_engine.application.worker import MaintenanceWorker
from search_engine.config import Settings
from search_engine.infrastructure.crawler import Crawler, SafeWebFetcher
from search_engine.infrastructure.database import Database
from search_engine.infrastructure.llm import OpenAICompatibleProvider
from search_engine.infrastructure.operation_store import SQLiteOperationStore
from search_engine.infrastructure.stores import (
    SQLiteActivityStore,
    SQLiteCollectionStore,
    SQLiteDocumentStore,
    SQLiteIndexStore,
    SQLiteSearchStore,
)
from search_engine.infrastructure.web_store import SQLiteWebResourceStore


@dataclass
class Services:
    """One composed graph shared by all HTTP workflows."""

    database: Database
    mutation_lock: Lock
    documents: DocumentService
    collections: CollectionService
    search: SearchService
    index: IndexService
    history: ActivityService
    answers: AnswerGenerationService
    operations: OperationService
    web: WebResourceService
    worker: MaintenanceWorker


def build_services(settings: Settings) -> Services:
    """Construct adapters and use cases without starting background tasks."""
    logging.basicConfig(
        level=settings.server.log_level.upper(), format="%(levelname)s %(name)s: %(message)s"
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    database = Database(settings.database, settings.storage.busy_timeout_ms)
    lock = Lock()
    documents = DocumentService(SQLiteDocumentStore(database), lock)
    collections = CollectionService(SQLiteCollectionStore(database))
    search = SearchService(SQLiteSearchStore(database), settings)
    index = IndexService(SQLiteIndexStore(database), lock)

    history = ActivityService(SQLiteActivityStore(database))
    answers = AnswerGenerationService(settings.llm, OpenAICompatibleProvider(settings.llm))
    operations = OperationService(
        SQLiteOperationStore(database, settings.operations.queue_capacity)
    )
    web = WebResourceService(SQLiteWebResourceStore(database))
    crawl_settings = settings.crawler
    worker = MaintenanceWorker(
        operations,
        web,
        Crawler(
            SafeWebFetcher(
                crawl_settings.timeout_seconds,
                crawl_settings.max_response_bytes,
                crawl_settings.max_redirects,
            ),
            crawl_settings.max_pages,
            crawl_settings.max_depth,
            crawl_settings.concurrency,
        ),
        index,
        search,
        lock,
        settings.operations.poll_seconds,
    )

    worker.answers = answers

    return Services(
        database,
        lock,
        documents,
        collections,
        search,
        index,
        history,
        answers,
        operations,
        web,
        worker,
    )
