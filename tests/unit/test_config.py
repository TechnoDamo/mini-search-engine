from contextlib import closing

import pytest
from pydantic import ValidationError

from search_engine.config import load_settings
from search_engine.infrastructure.database import Database


def test_precedence_and_nested_conversion(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.toml").write_text("[server]\nport=8100\n[llm]\ntop_k=8\n")
    (tmp_path / ".env").write_text("SEARCH_SERVER__PORT=8200\nSEARCH_LLM__ENABLED=false\n")
    monkeypatch.setenv("SEARCH_SERVER__PORT", "8300")
    settings = load_settings()
    assert settings.server.port == 8300
    assert settings.llm.top_k == 8
    assert settings.llm.enabled is False
    assert settings.ranking.k1 == 1.2


def test_typo_and_invalid_values_fail(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "config.toml"
    path.write_text("[server]\nprot=8000\n")
    with pytest.raises(ValidationError):
        load_settings()
    path.write_text('[server]\nhost="0.0.0.0"\n')
    with pytest.raises(ValidationError):
        load_settings()
    path.write_text("[storage]\nbusy_timeout_ms=-1\n")
    with pytest.raises(ValidationError):
        load_settings()


def test_sqlite_timeout_applied(tmp_path):
    database = Database(tmp_path / "test.sqlite", busy_timeout_ms=1234)
    with closing(database.connect()) as connection:
        assert connection.execute("PRAGMA busy_timeout").fetchone()[0] == 1234
