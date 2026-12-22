"""Explicit opt-in paid smoke test using synthetic, non-private document content."""

import asyncio
import json
import time

from search_engine.application.answers import AnswerGenerationService
from search_engine.config import load_settings
from search_engine.infrastructure.llm import OpenAICompatibleProvider


async def main() -> None:
    """Verify a real answer and its document citation without printing credentials."""
    settings = load_settings().llm
    service = AnswerGenerationService(settings, OpenAICompatibleProvider(settings))
    started = time.monotonic()
    answer = await service.generate(
        "What is the project codename and launch date?",
        [
            {
                "id": 7,
                "title": "Synthetic release note",
                "text": "The project codename is Cedar. Its launch date is 15 January 2027.",
                "score": 1.0,
            }
        ],
        True,
    )
    passed = (
        answer.get("status") == "generated"
        and answer.get("sources") == [7]
        and "Cedar" in answer.get("text", "")
        and "2027" in answer.get("text", "")
    )
    print(
        json.dumps(
            {
                "model": settings.model,
                "passed": passed,
                "elapsed_seconds": round(time.monotonic() - started, 2),
                "status": answer.get("status"),
            },
            ensure_ascii=False,
        )
    )
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
