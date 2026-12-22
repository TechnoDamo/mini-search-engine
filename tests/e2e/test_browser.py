"""Real browser core workflow, enabled explicitly in browser CI."""

import os
import socket
import subprocess
import sys
import time

import httpx
import pytest


@pytest.mark.skipif(
    os.environ.get("RUN_BROWSER_TESTS") != "1",
    reason="Enable RUN_BROWSER_TESTS=1 with Chromium installed",
)
def test_browser_document_search_and_worker(tmp_path):
    from playwright.sync_api import sync_playwright

    with socket.socket() as socket_:
        socket_.bind(("127.0.0.1", 0))
        port = socket_.getsockname()[1]
    environment = {
        **os.environ,
        "SEARCH_DATABASE": str(tmp_path / "browser.sqlite3"),
        "SEARCH_LLM__ENABLED": "false",
    }
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "search_engine.interfaces.api:app", "--port", str(port)],
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(50):
            try:
                if httpx.get(url + "/api/v1/health").status_code == 200:
                    break
            except httpx.RequestError:
                time.sleep(0.1)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            failures = []
            page.on("pageerror", lambda error: failures.append(str(error)))
            page.goto(url)
            page.locator("#title").fill("Unicode example")
            page.locator("#text").fill("😀 Python testing café")
            page.locator("#add-form button").click()
            page.locator("#document-list a").filter(has_text="Unicode example").wait_for()
            page.locator("#query").fill("Python")
            page.locator("#generate-answer").uncheck()
            page.locator("#search-form button").click()
            page.locator("#results a").click()
            assert page.locator("#viewer-text mark").inner_text() == "Python"
            page.locator("#rebuild").click()
            page.locator("#operations-list").get_by_text("rebuild", exact=False).wait_for()
            assert not failures
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
