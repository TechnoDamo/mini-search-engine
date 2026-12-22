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


def test_dns_rebinding_is_rejected_before_second_connection(monkeypatch):
    import httpx

    calls = []

    def resolve(*args, **kwargs):
        address = "93.184.216.34" if not calls else "127.0.0.1"
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))]

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    original = httpx.AsyncClient

    def handler(request):
        calls.append(str(request.url))
        assert request.headers["host"] == "example.test"
        assert request.extensions["sni_hostname"] == "example.test"
        return httpx.Response(302, headers={"location": "/next"})

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original(**kwargs, transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(AppError, match="unsafe"):
        asyncio.run(SafeWebFetcher().fetch("https://example.test/", "https://example.test/"))
    assert len(calls) == 1


def test_oversized_html_is_rejected(monkeypatch):
    import httpx

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    )
    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original(
            **kwargs,
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200, headers={"content-type": "text/html"}, content=b"x" * 100
                )
            ),
        ),
    )
    with pytest.raises(AppError, match="byte limit"):
        asyncio.run(SafeWebFetcher(max_bytes=20).fetch("https://example.test/"))
