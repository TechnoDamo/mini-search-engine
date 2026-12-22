"""OpenAI-compatible adapter with local-only credential loading and safe failures.

OpenAICompatibleProvider reads ROUTERAI_API_KEY from environment or .env,
sends bounded lexical context to the configured base URL, and parses the
OpenAI chat-completions response. Any network, parsing or validation error
returns a safe "failed" status instead of raising.
"""

import json
import os
from pathlib import Path

import httpx
from dotenv import dotenv_values

from search_engine.config import LLMSettings


class OpenAICompatibleProvider:
    """Send bounded lexical context to the configured provider; never log payloads."""

    def __init__(self, settings: LLMSettings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings, self.transport = settings, transport

    async def answer(self, context: list[dict], query: str) -> dict:
        settings = self.settings
        key = os.environ.get("ROUTERAI_API_KEY") or dotenv_values(".env").get("ROUTERAI_API_KEY")
        if not key or not settings.base_url or not settings.model:
            return {
                "status": "skipped",
                "text": "",
                "sources": [],
                "error": "Configure RouterAI credentials and model locally",
            }
        prompt_path = (
            Path(settings.system_prompt_path)
            if settings.system_prompt_path
            else Path(__file__).with_name("prompts") / "search_answer.txt"
        )
        try:
            async with httpx.AsyncClient(
                timeout=settings.timeout, transport=self.transport, follow_redirects=False
            ) as client:
                response = await client.post(
                    settings.base_url.rstrip("/") + "/chat/completions",
                    headers={"Authorization": f"Bearer {key}"},
                    json={
                        **settings.parameters,
                        "model": settings.model,
                        "messages": [
                            {"role": "system", "content": prompt_path.read_text()},
                            {
                                "role": "user",
                                "content": json.dumps(
                                    {"query": query, "documents": context}, ensure_ascii=False
                                ),
                            },
                        ],
                    },
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                value = json.loads(content)
                return {"status": "generated", "text": value["text"], "sources": value["sources"]}
        except (httpx.HTTPError, OSError, ValueError, KeyError, IndexError, TypeError):
            return {
                "status": "failed",
                "text": "",
                "sources": [],
                "error": "Answer provider failed or returned an invalid response",
            }
