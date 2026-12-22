import itertools
import math

from hypothesis import given
from hypothesis import strategies as st

from search_engine.domain.text import bm25, phrase_matches, tokenize


def test_unicode_offsets():
    text = "😀 Cafe\u0301 STRAßE 3.12!"
    tokens = tokenize(text)
    assert [t.term for t in tokens] == ["café", "strasse", "3", "12"]
    assert text[tokens[0].span.start : tokens[0].span.end] == "Cafe\u0301"


def test_repeated_phrase():
    assert phrase_matches(["a", "a"], {"a": {2, 3}})
    assert not phrase_matches(["a", "a"], {"a": {2, 4}})


def test_bm25_reference():
    assert math.isclose(bm25(1, 1, 2, 3, 3), math.log(2))
    assert bm25(1, 0, 0, 0, 0) == 0


@given(st.text())
def test_original_spans_are_ordered(text):
    tokens = tokenize(text)
    assert [t.position for t in tokens] == list(range(len(tokens)))
    for t in tokens:
        assert 0 <= t.span.start < t.span.end <= len(text)
    assert all(a.span.end <= b.span.start for a, b in itertools.pairwise(tokens))


def test_long_phrase_keeps_complete_match_in_snippet():
    from search_engine.domain.text import snippet

    query = ["alpha", "beta", "gamma", "delta", "epsilon", "zeta"]
    text = "prefix " + " ".join(query) + " suffix"
    excerpt, spans = snippet(text, query, size=15, phrase=True)
    assert " ".join(query) in excerpt
    assert len(spans) == len(query)
