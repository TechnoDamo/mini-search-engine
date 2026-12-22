"""Unicode lexical processing, positional matching, ranking and plain-text snippets.

Core algorithms:
- tokenize: split text into normalized tokens with original Unicode code-point spans.
- phrase_matches: check whether query terms appear consecutively in positional data.
- bm25: score one query term using standard BM25 with scope statistics.
- snippet: extract the best text window around query term occurrences.
"""

import math
import re
import unicodedata
from bisect import bisect_left, bisect_right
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


def _phrase_ends(tokens: Sequence[TokenOccurrence], query: Sequence[str]) -> dict[int, int]:
    """Find original phrase spans with a linear prefix-function scan."""
    if not query:
        return {}
    prefix = [0] * len(query)
    matched = 0
    for index in range(1, len(query)):
        while matched and query[index] != query[matched]:
            matched = prefix[matched - 1]
        if query[index] == query[matched]:
            matched += 1
        prefix[index] = matched
    result = {}
    matched = 0
    for index, token in enumerate(tokens):
        while matched and token.term != query[matched]:
            matched = prefix[matched - 1]
        if token.term == query[matched]:
            matched += 1
        if matched == len(query):
            result[tokens[index - len(query) + 1].span.start] = token.span.end
            matched = prefix[matched - 1]
    return result


def snippet(
    text: str, query: Sequence[str], size: int = 250, phrase: bool = False
) -> tuple[str, tuple[TextSpan, ...]]:
    """Choose the best word-aligned window without rescanning every token per hit.

    Complete phrases take priority, followed by distinct terms, occurrence count
    and earliest start. Long phrases/tokens may exceed the target size.
    """
    tokens = tokenize(text)
    terms = set(query)
    matches = [token for token in tokens if token.term in terms]
    if not matches:
        return text[:size], ()
    starts = [token.span.start for token in matches]
    ends = [token.span.end for token in matches]
    term_indices: dict[str, list[int]] = {}
    for index, token in enumerate(matches):
        term_indices.setdefault(token.term, []).append(index)
    words = list(re.finditer(r"\S+", text))
    word_starts = [word.start() for word in words]
    word_ends = [word.end() for word in words]
    phrase_ends = _phrase_ends(tokens, query) if phrase else {}
    phrase_starts = sorted(phrase_ends)
    best = None
    for token in matches:
        start = max(0, token.span.start - size // 4)
        word_index = bisect_right(word_starts, start) - 1
        if word_index >= 0 and word_ends[word_index] >= start:
            start = word_starts[word_index]
        end = min(len(text), max(start + size, phrase_ends.get(token.span.start, token.span.end)))
        word_index = bisect_left(word_ends, end)
        if word_index < len(words) and word_starts[word_index] <= end:
            end = word_ends[word_index]
        left, right = bisect_left(starts, start), bisect_right(ends, end)
        distinct = 0
        for indices in term_indices.values():
            index = bisect_left(indices, left)
            distinct += index < len(indices) and indices[index] < right
        phrase_index = bisect_left(phrase_starts, start)
        complete = (
            phrase_index < len(phrase_starts) and phrase_ends[phrase_starts[phrase_index]] <= end
        )
        score = (complete, distinct, right - left, -start)
        if best is None or score > best[0]:
            best = (score, start, end, left, right)
    assert best is not None
    _, start, end, left, right = best
    return text[start:end], tuple(
        TextSpan(token.span.start - start, token.span.end - start) for token in matches[left:right]
    )
