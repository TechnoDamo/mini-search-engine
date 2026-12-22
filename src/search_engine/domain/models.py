"""Identity-bearing entities and immutable search values.

This module defines all domain entity types (Document, Collection, WebResource,
Operation, ActivityEvent), immutable value objects (TextSpan, TokenOccurrence,
SearchQuery, SearchResult), and enumerated type constraints. Every entity
carries a frozen integer identity enforced by the Entity base class.
"""

from dataclasses import dataclass
from enum import StrEnum

from search_engine.domain.messages import message_for


class SearchMode(StrEnum):
    OR = "or"
    AND = "and"
    PHRASE = "phrase"


class CollectionType(StrEnum):
    LOCAL = "local"
    WEB = "web"
    MIXED = "mixed"


class DocumentFormat(StrEnum):
    TXT = "TXT"
    PDF = "PDF"
    DOCX = "DOCX"
    HTML = "HTML"


class WebResourceType(StrEnum):
    WEBSITE = "website"
    SECTION = "section"
    PAGE = "page"


class OperationType(StrEnum):
    CRAWL = "crawl"
    REFRESH = "refresh"
    REBUILD = "rebuild"
    LIVE_SEARCH = "live_search"


class OperationStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    CANCELLING = "cancelling"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"


class ActivityType(StrEnum):
    SEARCH = "search"
    ADD = "add"
    EDIT = "edit"
    DELETE = "delete"
    MEMBERSHIP = "membership"
    CLEAR = "clear"
    REBUILD = "rebuild"
    REFRESH = "refresh"
    CANCEL = "cancel"


class IndexingStatus(StrEnum):
    NOT_INDEXED = "not_indexed"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class CoverageType(StrEnum):
    PARTIAL = "partial"
    FULL = "full"


class SourceScope(StrEnum):
    ALL = "all"
    LOCAL = "local"
    WEB = "web"


@dataclass(eq=False)
class Entity:
    id: int

    def __setattr__(self, name: str, value: object) -> None:
        if name == "id" and "id" in self.__dict__:
            raise AttributeError("Entity identity is immutable")
        super().__setattr__(name, value)

    def __delattr__(self, name: str) -> None:
        if name == "id":
            raise AttributeError("Entity identity is immutable")
        super().__delattr__(name)

    def __eq__(self, other: object) -> bool:
        return type(self) is type(other) and self.id == other.id  # type: ignore[attr-defined]

    def __hash__(self) -> int:
        return hash((type(self), self.id))


@dataclass(eq=False)
class Document(Entity):
    title: str
    text: str
    token_count: int
    format: DocumentFormat = DocumentFormat.TXT
    web_resource_id: int | None = None


@dataclass(eq=False)
class Collection(Entity):
    name: str
    type: CollectionType


@dataclass(eq=False)
class WebResource(Entity):
    canonical_url: str
    type: WebResourceType
    parent_id: int | None


@dataclass(eq=False)
class Operation(Entity):
    type: OperationType
    status: OperationStatus


@dataclass(eq=False)
class ActivityEvent(Entity):
    type: ActivityType
    details: str


@dataclass(frozen=True)
class TextSpan:
    start: int
    end: int


@dataclass(frozen=True)
class TokenOccurrence:
    term: str
    position: int
    span: TextSpan


@dataclass(frozen=True)
class SearchQuery:
    text: str
    mode: SearchMode = SearchMode.OR
    source: SourceScope = SourceScope.ALL
    collections: tuple[int, ...] = ()


@dataclass(frozen=True)
class SearchResult:
    document_id: int
    title: str
    score: float
    snippet: str
    highlights: tuple[TextSpan, ...]


class AppError(Exception):
    """An expected failure with a stable machine-readable code."""

    def __init__(self, code: str, message: str | None = None, status: int = 400):
        message = message if message is not None else message_for(code)
        self.code, self.message, self.status = code, message, status
        super().__init__(message)
