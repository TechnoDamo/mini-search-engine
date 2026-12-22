"""Bounded HTTPS acquisition with pinned public DNS and explicit redirect validation.

SafeWebFetcher resolves DNS to public IPs only, pins connections to the
resolved address while sending the original Host header, validates redirects
against the configured scope, enforces robots.txt, and limits page size.
Crawler orchestrates concurrent bounded traversals outside write transactions.
"""

import asyncio
import ipaddress
import socket
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from search_engine.domain.models import AppError


def canonical_url(url: str) -> str:
    """Preserve path and query identity while rejecting unsafe URL syntax."""
    try:
        if any(ord(character) < 32 for character in url) or "\\" in url:
            raise ValueError("Invalid URL characters")
        value = urlsplit(url)
        if value.scheme != "https" or not value.hostname or value.username or value.password:
            raise ValueError("HTTPS without credentials required")
        if value.port not in (None, 443):
            raise ValueError("Only HTTPS port 443 is supported")
        host = value.hostname.encode("idna").decode("ascii").lower()
        if ":" in host:
            host = "[" + host + "]"
        return urlunsplit(("https", host, value.path or "/", value.query, ""))
    except (ValueError, UnicodeError) as exc:
        raise AppError("invalid_url", "Use an HTTPS URL without credentials on port 443") from exc


def in_scope(url: str, root: str, recursive: bool = True) -> bool:
    target, source = urlsplit(url), urlsplit(root)
    if target.hostname != source.hostname:
        return False
    if not recursive:
        return url == root
    path = source.path.rstrip("/")
    return target.path == source.path or target.path == path or target.path.startswith(path + "/")


@dataclass
class FetchedPage:
    requested_url: str
    url: str
    status: int
    title: str = ""
    text: str = ""
    links: list[str] = field(default_factory=list)
    redirects: list[dict] = field(default_factory=list)
    content_type: str = "text/html"


class SafeWebFetcher:
    """Resolve once per request and connect to a validated IP with TLS hostname checks."""

    def __init__(self, timeout: float = 30, max_bytes: int = 2_000_000, max_redirects: int = 5):
        self.timeout, self.max_bytes, self.max_redirects = timeout, max_bytes, max_redirects

    async def fetch(
        self, url: str, root: str | None = None, policy: RobotFileParser | None = None
    ) -> FetchedPage:
        requested = canonical_url(url)
        current = requested
        redirects = []
        for _ in range(self.max_redirects + 1):
            if policy is not None and not policy.can_fetch("MiniSearchEngine", current):
                raise AppError("robots_disallowed", "Redirect target is disallowed by robots.txt")
            parsed = urlsplit(current)
            host = parsed.hostname or ""
            addresses = await asyncio.to_thread(
                socket.getaddrinfo, host, 443, type=socket.SOCK_STREAM
            )
            ips = {str(entry[4][0]) for entry in addresses}
            if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
                raise AppError("unsafe_address", "Website resolves to an unsafe network address")
            ip = min(ips)
            authority = "[" + ip + "]" if ":" in ip else ip
            pinned = urlunsplit(("https", authority, parsed.path, parsed.query, ""))
            async with (
                httpx.AsyncClient(
                    timeout=self.timeout, trust_env=False, follow_redirects=False
                ) as client,
                client.stream(
                    "GET",
                    pinned,
                    headers={"Host": host, "User-Agent": "MiniSearchEngine/0.1"},
                    extensions={"sni_hostname": host},
                ) as response,
            ):
                status = response.status_code
                if status in (301, 302, 303, 307, 308):
                    next_url = canonical_url(urljoin(current, response.headers.get("location", "")))
                    if root and not in_scope(next_url, root):
                        raise AppError("redirect_scope", "Redirect leaves the configured source")
                    redirects.append({"from": current, "to": next_url, "status": status})
                    current = next_url
                    continue
                content = bytearray()
                async for chunk in response.aiter_bytes():
                    content.extend(chunk)
                    if len(content) > self.max_bytes:
                        raise AppError("response_too_large", "Website response exceeds byte limit")
                page = FetchedPage(requested, current, status, redirects=redirects)
                if status != 200:
                    return page
                content_type = response.headers.get("content-type", "").lower()
                if "text/plain" in content_type:
                    page.text = bytes(content).decode("utf-8", errors="replace")
                    return page
                if not any(t in content_type for t in ("text/html", "application/xhtml+xml")):
                    raise AppError("unsupported_content", "Website did not return HTML")
                soup = BeautifulSoup(bytes(content), "html.parser")
                page.title = soup.title.get_text(" ", strip=True) if soup.title else current
                for tag in soup(["script", "style", "nav", "header", "footer", "noscript"]):
                    tag.decompose()
                page.text = soup.get_text(" ", strip=True)
                for link in soup.find_all("a", href=True):
                    try:
                        page.links.append(canonical_url(urljoin(current, str(link["href"]))))
                    except AppError:
                        continue
                return page
        raise AppError("too_many_redirects", "Website exceeded redirect limit")


class Crawler:
    """Stage a bounded crawl outside transactions; temporary failures preserve old content."""

    def __init__(self, fetcher, max_pages: int = 1000, max_depth: int = 8, concurrency: int = 5):
        self.fetcher = fetcher
        self.max_pages, self.max_depth, self.concurrency = max_pages, max_depth, concurrency

    async def crawl(self, root: str, recursive: bool, cancelled) -> dict:
        root = canonical_url(root)
        origin = urlunsplit(("https", urlsplit(root).netloc, "/robots.txt", "", ""))
        robots = await self.fetcher.fetch(origin, origin)
        policy = RobotFileParser()
        if robots.status == 200:
            policy.parse(robots.text.splitlines())
        elif robots.status in (404, 410):
            policy.parse([])
        else:
            raise AppError("robots_unavailable", "Cannot establish robots.txt permission")
        pending = [(root, 0)]
        seen: set[str] = set()
        pages = []
        errors = []
        while pending and len(seen) < self.max_pages:
            if cancelled():
                raise AppError("cancelled", "Operation cancelled", 409)
            batch: list[tuple[str, int]] = []
            while pending and len(batch) < self.concurrency and len(seen) < self.max_pages:
                url, depth = pending.pop(0)
                if url in seen:
                    continue
                seen.add(url)
                if not policy.can_fetch("MiniSearchEngine", url):
                    errors.append({"url": url, "error": "robots_disallowed"})
                    continue
                batch.append((url, depth))
            results = await asyncio.gather(
                *(
                    self.fetcher.fetch(
                        url,
                        root
                        if recursive
                        else urlunsplit(("https", urlsplit(root).netloc, "/", "", "")),
                        policy,
                    )
                    for url, _ in batch
                ),
                return_exceptions=True,
            )
            for (url, depth), result in zip(batch, results, strict=True):
                if isinstance(result, BaseException):
                    errors.append({"url": url, "error": type(result).__name__})
                    continue
                if result.status == 200 and not any(
                    kind in result.content_type for kind in ("text/html", "application/xhtml+xml")
                ):
                    errors.append({"url": url, "error": "unsupported_content"})
                    continue
                pages.append(result)
                if recursive and depth < self.max_depth:
                    pending.extend(
                        (link, depth + 1)
                        for link in result.links
                        if in_scope(link, root) and link not in seen
                    )
        if not pages or all(page.status not in (200, 404, 410) for page in pages):
            raise AppError("crawl_failed", "No usable website response; prior content preserved")
        return {
            "pages": pages,
            "errors": errors,
            "limit_reached": bool(pending),
            "visited": len(seen),
        }
