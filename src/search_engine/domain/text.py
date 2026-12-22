"""Unicode lexical processing, positional matching, ranking and plain-text snippets."""

import math
import unicodedata
from collections.abc import Mapping, Sequence

from .models import TextSpan, TokenOccurrence


def tokenize(text: str) -> list[TokenOccurrence]:
    """Preserve original code-point spans; normalize complete lexical tokens only."""
    result: list[TokenOccurrence] = []
    start: int | None = None
    for index, character in enumerate(text + " "):
        category = unicodedata.category(character)[0]
        belongs = category in ("L", "N") or (category == "M" and start is not None)
        if belongs and start is None:
            start = index
        elif not belongs and start is not None:
            term = unicodedata.normalize("NFC", text[start:index]).casefold()
            result.append(TokenOccurrence(term, len(result), TextSpan(start, index)))
            start = None
    return result


def phrase_matches(terms: Sequence[str], positions: Mapping[str, set[int]]) -> bool:
    """Check ordered consecutive positions, including repeated query terms."""
    return bool(terms) and any(
        all(start + offset in positions.get(term, set()) for offset, term in enumerate(terms))
        for start in positions.get(terms[0], set())
    )


def bm25(
    tf: int, df: int, count: int, length: int, average: float, k1: float = 1.2, b: float = 0.75
) -> float:
    """Score one distinct query term using the complete selected corpus statistics."""
    if not tf or not count or not average:
        return 0.0
    return (
        math.log1p((count - df + 0.5) / (df + 0.5))
        * tf
        * (k1 + 1)
        / (tf + k1 * (1 - b + b * length / average))
    )


def snippet(
    text: str, query: Sequence[str], size: int = 250, phrase: bool = False
) -> tuple[str, tuple[TextSpan, ...]]:
    """Choose a word-aligned window; prefer full phrases, distinct terms, then density."""
    tokens = tokenize(text)
    terms = set(query)
    matches = [t for t in tokens if t.term in terms]
    if not matches:
        return text[:size], ()
    candidates = []
    for match in matches:
        start = max(0, match.span.start - size // 4)
        while start > 0 and not text[start - 1].isspace():
            start -= 1
        end = min(len(text), start + max(size, match.span.end - start))
        while end < len(text) and not text[end].isspace():
            end += 1
        selected = [t for t in matches if start <= t.span.start and t.span.end <= end]
        window_tokens = [t.term for t in tokens if start <= t.span.start and t.span.end <= end]
        complete = (
            any(window_tokens[i : i + len(query)] == list(query) for i in range(len(window_tokens)))
            if phrase
            else False
        )
        candidates.append(
            (
                (complete, len({t.term for t in selected}), len(selected), -start),
                start,
                end,
                selected,
            )
        )
    _, start, end, selected = max(candidates, key=lambda candidate: candidate[0])
    return text[start:end], tuple(
        TextSpan(t.span.start - start, t.span.end - start) for t in selected
    )
