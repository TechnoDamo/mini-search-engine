from contextlib import closing

import pytest
from hypothesis import HealthCheck, given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from search_engine.domain.models import AppError, SearchMode, SearchQuery
from search_engine.domain.text import tokenize
from search_engine.infrastructure.database import Database, SQLiteUnitOfWork
from search_engine.infrastructure.repositories import SQLiteDocumentRepository


def ids(search, query, mode=SearchMode.OR, collections=()):
    return [
        r["document_id"]
        for r in search.search(SearchQuery(query, mode, collections=collections))["items"]
    ]


def test_crud_persistence_rebuild(services):
    docs, search, _, index, db = services
    a = docs.save("A", "Python!")
    b = docs.save("B", "Python testing testing")
    assert ids(search, "PYTHON, testing", SearchMode.AND) == [b["id"]]
    assert set(ids(search, "python testing")) == {a["id"], b["id"]}
    docs.save("B", "new words", b["id"])
    assert ids(search, "testing") == []
    index.rebuild()
    assert ids(search, "python") == [a["id"]]
    docs.delete(a["id"])
    assert ids(search, "python") == []
    with closing(Database(db.path).connect()) as connection:
        assert connection.execute("SELECT COUNT(*) FROM content_documents").fetchone()[0] == 1
    assert docs.save("C", "new")["id"] > b["id"]


def test_phrase_and_ties(services):
    docs, search, *_ = services
    a = docs.save("A", "a a b")
    b = docs.save("B", "a b a")
    assert ids(search, "a a", SearchMode.PHRASE) == [a["id"]]
    assert ids(search, "a") == [a["id"], b["id"]]
    with pytest.raises(AppError, match="searchable"):
        ids(search, "...")


def test_atomic_rollback(services):
    docs, search, _, _, db = services
    a = docs.save("A", "old")
    with pytest.raises(RuntimeError), SQLiteUnitOfWork(db) as uow:
        SQLiteDocumentRepository(uow.connection).save("A", "new", tokenize("new"), a["id"])
        raise RuntimeError("injected failure")
    assert ids(search, "old") == [a["id"]]
    assert ids(search, "new") == []


def test_scope_and_deletion(services):
    docs, search, collections, *_ = services
    a = docs.save("A", "word")
    b = docs.save("B", "word")
    x, y = collections.create("X"), collections.create("Y")
    for c in (x, y):
        collections.document(c["id"], a["id"])
    collections.document(x["id"], b["id"])
    assert ids(search, "word", collections=(x["id"], y["id"])) == [a["id"], b["id"]]
    assert collections.impact(x["id"]) == {"exclusive": [b["id"]], "shared": [a["id"]]}
    collections.delete(x["id"], exclusive=True)
    assert ids(search, "word") == [a["id"]]


def test_schema_and_indexes(services):
    db = services[-1]
    with closing(db.connect()) as c:
        tables = c.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        assert len(tables) == 20
        assert c.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert "idx_postings_term" in str(
            [
                tuple(r)
                for r in c.execute(
                    "EXPLAIN QUERY PLAN SELECT * FROM search_postings WHERE term_id=1"
                )
            ]
        )


@given(
    st.lists(st.lists(st.sampled_from(["alpha", "beta", "gamma"]), max_size=10), max_size=8),
    st.lists(st.sampled_from(["alpha", "beta", "delta"]), min_size=1, max_size=3),
    st.sampled_from(list(SearchMode)),
)
@hypothesis_settings(suppress_health_check=[HealthCheck.function_scoped_fixture], max_examples=50)
def test_index_against_independent_scan(services, corpus, terms, mode):
    docs, search, *_ = services
    for doc in docs.list(limit=1000)["items"]:
        docs.delete(doc["id"])
    expected = set()
    for words in corpus:
        doc = docs.save("test", " ".join(words))
        if mode == SearchMode.OR:
            matches = bool(set(words) & set(terms))
        elif mode == SearchMode.AND:
            matches = set(terms) <= set(words)
        else:
            matches = any(words[i : i + len(terms)] == terms for i in range(len(words)))
        if matches:
            expected.add(doc["id"])
    assert set(ids(search, " ".join(terms), mode)) == expected


def test_scoped_bm25_uses_all_scoped_documents(services):
    import math

    docs, search, collections, _, _ = services
    first = docs.save("A", "apple")
    second = docs.save("B", "banana")
    docs.save("Outside", "apple apple apple apple")
    group = collections.create("Scope", "local")
    for doc in [first, second]:
        collections.document(group["id"], doc["id"])
    result = search.search(SearchQuery("apple apple", collections=(group["id"],)))
    assert len(result["items"]) == 1
    assert math.isclose(result["items"][0]["score"], math.log(2))


def test_invalid_unicode_is_rejected(services):
    with pytest.raises(AppError, match="valid Unicode"):
        services[0].save("bad", "\ud800")


def test_distinct_uploads_and_wal_snapshot(services):
    docs, search, *_, database = services
    first = docs.save("Same", "identical words")
    with SQLiteUnitOfWork(database, False) as snapshot:
        before = snapshot.connection.execute("SELECT COUNT(*) FROM content_documents").fetchone()[0]
        second = docs.save("Same", "identical words")
        assert second["id"] != first["id"]
        assert (
            snapshot.connection.execute("SELECT COUNT(*) FROM content_documents").fetchone()[0]
            == before
        )
    assert len(ids(search, "identical")) == 2
    docs.delete(first["id"])
    assert ids(search, "identical") == [second["id"]]


def test_mutation_lock_rejects_index_changes(services):
    docs = services[0]
    with docs.mutation_lock, pytest.raises(AppError, match="rebuild"):
        docs.save("A", "text")
