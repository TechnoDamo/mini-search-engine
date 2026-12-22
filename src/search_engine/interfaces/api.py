"""Local REST API shared by the browser and command line."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

import anyio
from fastapi import FastAPI, File, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from filelock import FileLock
from pydantic import BaseModel, Field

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
from search_engine.config import Settings, load_settings
from search_engine.domain.models import AppError, SearchMode, SearchQuery
from search_engine.infrastructure.crawler import Crawler, SafeWebFetcher
from search_engine.infrastructure.database import Database, SQLiteUnitOfWork
from search_engine.infrastructure.llm import OpenAICompatibleProvider


class DocumentInput(BaseModel):
    title: str
    text: str


class CollectionInput(BaseModel):
    name: str
    type: str = "mixed"


class RefreshInput(BaseModel):
    resource_ids: list[int] = Field(default_factory=list)
    collections: list[int] = Field(default_factory=list)


class WebInput(BaseModel):
    url: str
    type: str = "page"


class SearchInput(BaseModel):
    query: str
    mode: SearchMode = SearchMode.OR
    source: str = "all"
    collections: list[int] = Field(default_factory=list)
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
    generate_answer: bool = True


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    database = Database(settings.database, settings.storage.busy_timeout_ms)
    lock = Lock()
    documents = DocumentService(database, lock)
    collections = CollectionService(database)
    search = SearchService(database, settings)
    index = IndexService(database, lock)
    answers = AnswerGenerationService(settings.llm, OpenAICompatibleProvider(settings.llm))
    operations = OperationService(database, settings.operations.queue_capacity)
    web = WebResourceService(database)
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

    @asynccontextmanager
    async def lifespan(app):
        process_lock = FileLock(str(settings.database) + ".lock", timeout=0)
        process_lock.acquire()
        worker.stopping = False
        task = asyncio.create_task(worker.run())
        try:
            yield
        finally:
            worker.stopping = True
            await task
            process_lock.release()

    app = FastAPI(lifespan=lifespan, title="Mini Search Engine", version="0.1.0")

    import sqlite3

    @app.exception_handler(sqlite3.IntegrityError)
    async def integrity_error(_, exc):
        from fastapi.responses import JSONResponse

        return JSONResponse(
            status_code=409,
            content={
                "error_code": "constraint_violation",
                "message": "This operation violates a membership or data constraint",
            },
        )

    @app.exception_handler(AppError)
    async def app_error(_, exc: AppError):
        from fastapi.responses import JSONResponse

        return JSONResponse(
            status_code=exc.status, content={"error_code": exc.code, "message": exc.message}
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(_, exc):
        from fastapi.responses import JSONResponse

        return JSONResponse(
            status_code=422,
            content={
                "error_code": "validation_error",
                "message": "Invalid request",
                "details": [{"field": list(e["loc"]), "message": e["msg"]} for e in exc.errors()],
            },
        )

    @app.get("/api/v1/settings")
    def get_settings():
        value = settings.model_dump(mode="json")
        value["llm"].pop("parameters", None)  # Provider extensions may contain sensitive values.
        return value

    @app.get("/api/v1/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/v1/documents")
    def list_documents(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        return documents.list(limit, offset)

    @app.post("/api/v1/documents", status_code=201)
    def add_document(value: DocumentInput):
        return documents.save(value.title, value.text)

    upload_file_param = File(...)

    @app.post("/api/v1/documents/upload", status_code=201)
    async def upload_document(file: UploadFile = upload_file_param):
        from search_engine.infrastructure.extractors import extract

        filename = file.filename or ""
        content = await file.read(settings.documents.max_upload_bytes + 1)
        if len(content) > settings.documents.max_upload_bytes:
            raise AppError(
                "file_too_large",
                f"Maximum upload size is {settings.documents.max_upload_bytes} bytes",
                413,
            )
        text, format = await anyio.to_thread.run_sync(extract, content, filename)
        return await anyio.to_thread.run_sync(
            lambda: documents.save(Path(filename).stem, text, format=format, filename=filename)
        )

    @app.post("/api/v1/documents/{document_id}/replace")
    async def replace_document(document_id: int, file: UploadFile = upload_file_param):
        from search_engine.infrastructure.extractors import extract

        filename = file.filename or ""
        content = await file.read(settings.documents.max_upload_bytes + 1)
        if len(content) > settings.documents.max_upload_bytes:
            raise AppError("file_too_large", "Replacement exceeds upload limit", 413)
        text, format = await anyio.to_thread.run_sync(extract, content, filename)
        return await anyio.to_thread.run_sync(
            lambda: documents.save(Path(filename).stem, text, document_id, format, filename)
        )

    @app.get("/api/v1/documents/{document_id}")
    def get_document(document_id: int, query: str = ""):
        return documents.get(document_id, query)

    @app.put("/api/v1/documents/{document_id}")
    def edit_document(document_id: int, value: DocumentInput):
        return documents.save(value.title, value.text, document_id)

    @app.delete("/api/v1/documents/{document_id}", status_code=204)
    def delete_document(document_id: int):
        documents.delete(document_id)

    @app.post("/api/v1/search")
    async def search_documents(value: SearchInput):
        result = await anyio.to_thread.run_sync(
            lambda: search.search(
                SearchQuery(value.query, value.mode, value.source, tuple(value.collections)),
                value.limit,
                value.offset,
            )
        )
        context = result.pop("_context")
        result["answer"] = await answers.generate(value.query, context, value.generate_answer)
        return result

    @app.post("/api/v1/search/live", status_code=202)
    def live_search(value: SearchInput):
        from search_engine.domain.text import tokenize

        if not tokenize(value.query):
            raise AppError("empty_query", "Enter at least one searchable word", 422)
        resource_ids: list[int] = []
        with SQLiteUnitOfWork(database, False) as uow:
            if value.source != "local":
                if value.collections:
                    for collection_id in value.collections:
                        resource_ids.extend(
                            row[0]
                            for row in uow.connection.execute(
                                "SELECT resource_id FROM collection_web_resources WHERE collection_id=?",
                                (collection_id,),
                            )
                        )
                else:
                    resource_ids = [
                        row[0]
                        for row in uow.connection.execute(
                            "SELECT w.id FROM web_resources w JOIN web_coverage_types c ON c.id=w.coverage_id WHERE c.name='full'"
                        )
                    ]
        return operations.enqueue(
            "live_search", {"resource_ids": sorted(set(resource_ids)), "search": value.model_dump()}
        )

    @app.get("/api/v1/collections")
    def list_collections(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        return collections.list(limit, offset)

    @app.post("/api/v1/collections", status_code=201)
    def add_collection(value: CollectionInput):
        return collections.create(value.name, value.type)

    @app.get("/api/v1/collections/{collection_id}/documents")
    def collection_documents(collection_id: int):
        return {"document_ids": collections.members(collection_id)}

    @app.get("/api/v1/collections/{collection_id}/impact")
    def collection_impact(collection_id: int):
        return collections.impact(collection_id)

    @app.put("/api/v1/collections/{collection_id}/documents/{document_id}", status_code=204)
    def add_to_collection(collection_id: int, document_id: int):
        collections.document(collection_id, document_id)

    @app.delete("/api/v1/collections/{collection_id}/documents/{document_id}", status_code=204)
    def remove_from_collection(collection_id: int, document_id: int):
        collections.document(collection_id, document_id, True)

    @app.delete("/api/v1/collections/{collection_id}", status_code=204)
    def delete_collection(
        collection_id: int, exclusive: bool = False, shared: bool = False, confirm: bool = False
    ):
        if not lock.acquire(blocking=False):
            raise AppError("index_busy", "Index rebuild is in progress", 409)
        try:
            collections.delete(collection_id, exclusive, shared, confirm)
        finally:
            lock.release()

    @app.post("/api/v1/index/rebuild", status_code=202)
    def rebuild():
        return operations.enqueue("rebuild", {})

    @app.get("/api/v1/operations")
    def list_operations(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        return operations.list(limit, offset)

    @app.get("/api/v1/operations/{operation_id}")
    def get_operation(operation_id: int):
        return operations.get(operation_id)

    @app.post("/api/v1/operations/{operation_id}/cancel", status_code=204)
    def cancel_operation(operation_id: int):
        operations.cancel(operation_id)

    @app.post("/api/v1/web-resources/refresh", status_code=202)
    def bulk_refresh(value: RefreshInput):
        ids = set(value.resource_ids)
        with SQLiteUnitOfWork(database, False) as uow:
            for collection_id in value.collections:
                ids.update(
                    row[0]
                    for row in uow.connection.execute(
                        "SELECT resource_id FROM collection_web_resources WHERE collection_id=?",
                        (collection_id,),
                    )
                )
            if not ids and not value.collections and not value.resource_ids:
                ids.update(
                    row[0]
                    for row in uow.connection.execute(
                        "SELECT w.id FROM web_resources w JOIN web_coverage_types c ON c.id=w.coverage_id WHERE c.name='full'"
                    )
                )
        for resource_id in ids:
            web.get(resource_id)
        return operations.enqueue("refresh", {"resource_ids": sorted(ids)})

    @app.get("/api/v1/web-resources")
    def list_web(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        return web.list(limit, offset)

    @app.post("/api/v1/web-resources", status_code=201)
    def add_web(value: WebInput):
        return web.add(value.url, value.type)

    @app.delete("/api/v1/web-resources/{resource_id}", status_code=204)
    def delete_web(resource_id: int):
        if not lock.acquire(blocking=False):
            raise AppError("index_busy", "Index rebuild is in progress", 409)
        try:
            web.delete(resource_id)
        finally:
            lock.release()

    @app.post("/api/v1/web-resources/{resource_id}/refresh", status_code=202)
    def refresh_web(resource_id: int):
        web.get(resource_id)
        queued = operations.enqueue("refresh", {"resource_id": resource_id})
        web.set_status(resource_id, "queued")
        return queued

    @app.put("/api/v1/collections/{collection_id}/web-resources/{resource_id}", status_code=204)
    def add_web_member(collection_id: int, resource_id: int):
        web.membership(collection_id, resource_id)

    @app.delete("/api/v1/collections/{collection_id}/web-resources/{resource_id}", status_code=204)
    def remove_web_member(collection_id: int, resource_id: int):
        web.membership(collection_id, resource_id, True)

    @app.get("/api/v1/activities")
    def activities(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        with SQLiteUnitOfWork(database, False) as uow:
            c = uow.connection
            total = c.execute("SELECT COUNT(*) FROM history_activities").fetchone()[0]
            rows = c.execute(
                "SELECT a.id,t.name AS type,a.details_json,a.occurred_at FROM history_activities a JOIN history_activity_types t ON t.id=a.type_id ORDER BY a.id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            )
            return {
                "items": [dict(row) for row in rows],
                "total": total,
                "limit": limit,
                "offset": offset,
            }

    @app.delete("/api/v1/activities", status_code=204)
    def clear_activities():
        with SQLiteUnitOfWork(database) as uow:
            uow.connection.execute("DELETE FROM history_activities")

    static = Path(__file__).with_name("static")
    app.mount("/assets", StaticFiles(directory=static), name="assets")

    @app.get("/")
    def home():
        return FileResponse(static / "index.html")

    return app


app = create_app()
