"""Verify optional AI never makes an external request without explicit configuration."""

import asyncio

from search_engine.config import LLMSettings
from search_engine.infrastructure.llm import OpenAICompatibleProvider


def test_unconfigured_model_does_not_call_http(monkeypatch):
    monkeypatch.setenv("ROUTERAI_API_KEY", "offline-test-key")

    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected external network request")

    monkeypatch.setattr("httpx.AsyncClient.post", forbidden)
    result = asyncio.run(OpenAICompatibleProvider(LLMSettings()).answer([], "query"))
    assert result["status"] == "skipped"
