from threading import Lock

import pytest

from search_engine.application.services import (
    CollectionService,
    DocumentService,
    IndexService,
    SearchService,
)
from search_engine.config import Settings
from search_engine.infrastructure.database import Database


@pytest.fixture
def services(tmp_path):
    settings = Settings(database=tmp_path / "test.sqlite3", _env_file=None)
    database = Database(settings.database)
    lock = Lock()
    return (
        DocumentService(database, lock),
        SearchService(database, settings),
        CollectionService(database),
        IndexService(database, lock),
        database,
    )
