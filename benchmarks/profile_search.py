"""Reproducible local cProfile search measurement at three corpus sizes."""

import cProfile
import io
import pstats
import tempfile
import time
from pathlib import Path
from threading import Lock

from search_engine.application.services import DocumentService, SearchService
from search_engine.config import Settings
from search_engine.domain.models import SearchQuery
from search_engine.infrastructure.database import Database
from search_engine.infrastructure.stores import SQLiteDocumentStore, SQLiteSearchStore


def measure(size: int) -> tuple[float, str]:
    with tempfile.TemporaryDirectory() as directory:
        settings = Settings(database=Path(directory) / "bench.sqlite3", _env_file=None)
        database = Database(settings.database)
        documents = DocumentService(SQLiteDocumentStore(database), Lock())
        for number in range(size):
            documents.save(f"Document {number}", f"python testing example {number} " * 4)
        search = SearchService(SQLiteSearchStore(database), settings)
        profile = cProfile.Profile()
        start = time.perf_counter()
        profile.enable()
        for _ in range(20):
            search.search(SearchQuery("python testing"))
        profile.disable()
        duration = (time.perf_counter() - start) / 20
        output = io.StringIO()
        pstats.Stats(profile, stream=output).strip_dirs().sort_stats("cumulative").print_stats(8)
        return duration, output.getvalue()


if __name__ == "__main__":
    for corpus_size in (10, 100, 500):
        elapsed, report = measure(corpus_size)
        print(f"{corpus_size} docs: {elapsed * 1000:.3f} ms/search")
        print(report)
