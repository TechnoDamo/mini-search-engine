"""Local REST API shared by the browser and command line."""

from pathlib import Path
from threading import Lock

import anyio
from fastapi import FastAPI, File, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from search_engine.application.answers import AnswerGenerationService
from search_engine.application.services import (
    CollectionService,
    DocumentService,
    IndexService,
    SearchService,
)
from search_engine.config import Settings, load_settings
from search_engine.domain.models import AppError, SearchMode, SearchQuery
from search_engine.infrastructure.database import Database, SQLiteUnitOfWork
from search_engine.infrastructure.llm import OpenAICompatibleProvider


class DocumentInput(BaseModel):
    title: str
    text: str


class CollectionInput(BaseModel):
    name: str
    type: str = "mixed"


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
    app = FastAPI(title="Mini Search Engine", version="0.1.0")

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
        collections.delete(collection_id, exclusive, shared, confirm)

    @app.post("/api/v1/index/rebuild")
    def rebuild():
        index.rebuild()
        return {"status": "completed"}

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
