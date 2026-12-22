from hypothesis import given
from hypothesis import strategies as st

from search_engine.domain.text import snippet


@given(
    st.lists(st.sampled_from(["alpha", "beta", "gamma", "delta"]), min_size=1, max_size=30),
    st.sets(st.sampled_from(["alpha", "beta", "absent"]), min_size=1),
    st.integers(min_value=5, max_value=60),
)
def test_snippet_matches_exhaustive_window_oracle(words, terms, size):
    text = " ".join(words)
    candidates = []
    offset = 0
    for word in words:
        if word in terms:
            start = max(0, offset - size // 4)
            while start > 0 and not text[start - 1].isspace():
                start -= 1
            end = min(len(text), max(start + size, offset + len(word)))
            while end < len(text) and not text[end].isspace():
                end += 1
            window = text[start:end].split()
            score = (len(set(window) & terms), sum(word in terms for word in window), -start)
            candidates.append((score, text[start:end]))
        offset += len(word) + 1
    expected = max(candidates, key=lambda candidate: candidate[0])[1] if candidates else text[:size]
    actual, spans = snippet(text, sorted(terms), size)
    assert actual == expected
    assert all(actual[span.start : span.end] in terms for span in spans)
