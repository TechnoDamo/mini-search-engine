"""Identity-bearing entities and immutable search values."""

from dataclasses import dataclass
from enum import StrEnum


class SearchMode(StrEnum):
    OR = "or"
    AND = "and"
    PHRASE = "phrase"


@dataclass(eq=False)
class Entity:
    id: int

    def __eq__(self, other: object) -> bool:
        return type(self) is type(other) and self.id == other.id  # type: ignore[attr-defined]

    def __hash__(self) -> int:
        return hash((type(self), self.id))


@dataclass(eq=False)
class Document(Entity):
    title: str
    text: str
    token_count: int
    format: str = "TXT"
    web_resource_id: int | None = None


@dataclass(eq=False)
class Collection(Entity):
    name: str
    type: str


@dataclass(eq=False)
class WebResource(Entity):
    canonical_url: str
    type: str
    parent_id: int | None


@dataclass(eq=False)
class Operation(Entity):
    type: str
    status: str


@dataclass(eq=False)
class ActivityEvent(Entity):
    type: str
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
    source: str = "all"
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

    def __init__(self, code: str, message: str, status: int = 400):
        self.code, self.message, self.status = code, message, status
        super().__init__(message)
