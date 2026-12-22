"""Small core-owned dependency contracts."""

from typing import Any, Protocol

from search_engine.domain.models import Document, TokenOccurrence


class DocumentRepository(Protocol):
    def get(self, document_id: int) -> Document: ...
    def delete(self, document_id: int) -> None: ...
    def index(self, document_id: int, tokens: list[TokenOccurrence]) -> None: ...


class LLMProvider(Protocol):
    async def answer(self, context: list[dict[str, Any]], query: str) -> dict[str, Any]: ...


class ContentExtractor(Protocol):
    def extract(self, content: bytes, filename: str) -> tuple[str, str]: ...


class WebFetcher(Protocol):
    async def fetch(self, url: str) -> Any: ...
