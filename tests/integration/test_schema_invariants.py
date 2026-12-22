import sqlite3
from contextlib import closing

import pytest

from search_engine.infrastructure.database import Database, SQLiteUnitOfWork
from search_engine.infrastructure.repositories import lookup
from search_engine.infrastructure.web_store import SQLiteWebResourceStore


def test_migrations_are_repeatable_and_hierarchy_has_no_cycles(services):
    database = services[-1]
    store = SQLiteWebResourceStore(database)
    website = store.add("https://example.com/", "website")
    section = store.add("https://example.com/docs/", "section")
    with pytest.raises(sqlite3.IntegrityError), SQLiteUnitOfWork(database) as uow:
        uow.connection.execute(
            "UPDATE web_resources SET parent_id=? WHERE id=?", (section["id"], section["id"])
        )
    with pytest.raises(sqlite3.IntegrityError), SQLiteUnitOfWork(database) as uow:
        uow.connection.execute(
            "INSERT INTO web_url_aliases(alias_url,resource_id) VALUES(?,?)",
            ("https://example.com/alias", website["id"]),
        )
    Database(database.path)
    with closing(database.connect()) as connection:
        assert (
            connection.execute(
                "SELECT version FROM system_schema_migrations ORDER BY version"
            ).fetchall()[1][0]
            == 2
        )
        assert not connection.execute("PRAGMA foreign_key_check").fetchall()


def test_local_html_and_source_format_are_rejected(services):
    document_service, *_ = services
    document = document_service.save("A", "text")
    database = services[-1]
    with pytest.raises(sqlite3.IntegrityError), SQLiteUnitOfWork(database) as uow:
        uow.connection.execute(
            "UPDATE content_documents SET format_id=? WHERE id=?",
            (lookup(uow.connection, "content_document_formats", "HTML"), document["id"]),
        )
