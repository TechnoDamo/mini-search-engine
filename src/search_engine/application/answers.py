"""Lexical context selection and citation validation independent of providers.

AnswerGenerationService chooses bounded top-K context based on BM25 scores,
applies the configured provider semaphore, and validates returned citations
against the set of supplied document IDs. Provider or citation failures never
break ordinary search results.
"""

import asyncio
from typing import Any

from search_engine.application.contracts import LLMProvider
from search_engine.config import LLMSettings


class AnswerGenerationService:
    """Bound transmitted text and accept citations only to supplied document IDs."""

    def __init__(self, settings: LLMSettings, provider: LLMProvider):
        self.settings, self.provider = settings, provider
        self.semaphore = asyncio.Semaphore(settings.max_concurrent_requests)

    async def generate(self, query: str, ranked: list[dict[str, Any]], requested: bool) -> dict:
        if not requested or not self.settings.enabled:
            return {"status": "disabled", "text": "", "sources": []}
        # UTF-8 bytes bound tokens conservatively, including JSON delimiters.
        import json

        budget = self.settings.max_context_tokens
        context = []
        for item in ranked[: self.settings.top_k]:
            if item["score"] < self.settings.min_bm25_score:
                continue
            document = {"id": item["id"], "title": item["title"][:200], "text": ""}
            remaining = budget - len(json.dumps(document, ensure_ascii=False).encode("utf-8")) - 4
            if remaining <= 0:
                break
            document["text"] = (
                item["text"].encode("utf-8")[:remaining].decode("utf-8", errors="ignore")
            )
            cost = len(json.dumps(document, ensure_ascii=False).encode("utf-8")) + 4
            if cost > budget:
                # Escaped control characters may enlarge the serialized payload.
                continue
            budget -= cost
            context.append(document)
        if not context:
            return {"status": "skipped", "text": "", "sources": [], "error": "No eligible context"}
        try:
            async with self.semaphore:
                answer = await self.provider.answer(context, query)
            if answer.get("status") != "generated":
                return answer
            allowed = {item["id"] for item in context}
            citations = answer.get("sources")
            if (
                not isinstance(answer.get("text"), str)
                or not isinstance(citations, list)
                or not citations
            ):
                raise ValueError("Invalid answer")
            if any(type(source) is not int or source not in allowed for source in citations):
                raise ValueError("Invalid citation")
            return {
                "status": "generated",
                "text": answer["text"],
                "sources": list(dict.fromkeys(citations)),
            }
        except Exception:  # noqa: BLE001 - optional provider failures must preserve search
            return {
                "status": "failed",
                "text": "",
                "sources": [],
                "error": "Answer generation or citation validation failed",
            }
