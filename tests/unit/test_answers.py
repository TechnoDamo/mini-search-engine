import asyncio
import json

import httpx

from search_engine.application.answers import AnswerGenerationService
from search_engine.config import LLMSettings
from search_engine.infrastructure.llm import OpenAICompatibleProvider


class Provider:
    def __init__(self, sources):
        self.sources = sources
        self.calls = 0

    async def answer(self, context, query):
        self.calls += 1
        return {"status": "generated", "text": "An answer", "sources": self.sources}


def test_disabled_and_invalid_citations():
    provider = Provider([999])
    service = AnswerGenerationService(LLMSettings(), provider)
    context = [{"id": 1, "title": "A", "text": "evidence", "score": 1}]
    assert asyncio.run(service.generate("word", context, False))["status"] == "disabled"
    assert provider.calls == 0
    assert asyncio.run(service.generate("word", context, True))["status"] == "failed"
    provider.sources = [1]
    assert asyncio.run(service.generate("word", context, True))["sources"] == [1]


def test_real_adapter_with_controlled_http(monkeypatch):
    monkeypatch.setenv("ROUTERAI_API_KEY", "test-local-key")

    def handler(request):
        assert request.headers["Authorization"] == "Bearer test-local-key"
        assert json.loads(request.content)["model"] == "test-model"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps({"text": "yes", "sources": [1]})}}]
            },
        )

    provider = OpenAICompatibleProvider(
        LLMSettings(base_url="https://example.test", model="test-model"),
        httpx.MockTransport(handler),
    )
    assert (
        asyncio.run(provider.answer([{"id": 1, "text": "evidence"}], "word"))["status"]
        == "generated"
    )


def test_provider_failure_is_safe(monkeypatch):
    monkeypatch.setenv("ROUTERAI_API_KEY", "test-local-key")
    provider = OpenAICompatibleProvider(
        LLMSettings(base_url="https://example.test", model="test-model"),
        httpx.MockTransport(lambda request: httpx.Response(500)),
    )
    result = asyncio.run(provider.answer([], "word"))
    assert result["status"] == "failed"
    assert "test-local-key" not in str(result)
