import asyncio
import socket

import pytest

from search_engine.domain.models import AppError
from search_engine.infrastructure.crawler import SafeWebFetcher


@pytest.mark.parametrize(
    "address", ["127.0.0.1", "10.1.2.3", "169.254.169.254", "::1", "192.168.1.1"]
)
def test_private_resolution_is_rejected(monkeypatch, address):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))],
    )
    with pytest.raises(AppError, match="unsafe"):
        asyncio.run(SafeWebFetcher().fetch("https://example.test/"))
