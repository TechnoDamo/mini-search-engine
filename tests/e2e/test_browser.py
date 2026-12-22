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
        [
            sys.executable,
            "-m",
            "uvicorn",
            "search_engine.interfaces.api:create_app",
            "--factory",
            "--port",
            str(port),
        ],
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
            page.set_default_timeout(5000)
            failures = []
            page.on("pageerror", lambda error: failures.append(str(error)))
            page.goto(url)
            page.locator("#title").fill("Unicode example")
            page.locator("#text").fill("😀 Python testing café")
            page.locator("#add-form button").click()
            page.locator("#document-list a").filter(has_text="Unicode example").wait_for()
            page.locator("#document-list .doc-row").filter(has_text="Unicode example").get_by_role(
                "button", name="Edit", exact=True
            ).click()
            page.locator("#editor-title").fill("Unicode example edited")
            page.locator("#editor-text").fill("😀 Python testing café revised")
            page.locator("#editor-save").click()
            page.locator("#document-list a").filter(has_text="Unicode example edited").wait_for()
            page.locator("#query").fill("Python")
            page.locator("#generate-answer").uncheck()
            page.locator("#search-form button").click()
            page.locator("#results a").click()
            assert page.locator("#viewer-text mark").inner_text() == "Python"
            page.locator("#rebuild").click()
            page.locator("#operations-list").get_by_text("rebuild", exact=False).wait_for()
            from playwright.sync_api import expect

            page.locator("#activity-tab").click()
            expect(page.locator("#activity")).to_be_visible()
            page.locator("#operations-tab").click()
            page.locator("#collection-name").fill("Local collection")
            page.locator("#collection-type").select_option("local")
            page.locator("#collection-form button").click()
            page.locator("#collection-list article").filter(has_text="Local collection").wait_for()
            groups = httpx.get(url + "/api/v1/collections").json()["items"]
            assert groups[0]["type"] == "local"
            page.locator("#collection-list .collection-row").filter(
                has_text="Local collection"
            ).get_by_role("button", name="Edit collection", exact=True).click()
            page.locator("#collection-editor-name").fill("Renamed collection")
            page.locator("#collection-editor-type").select_option("mixed")
            page.locator("dialog.editor-dialog").get_by_role(
                "button", name="Save changes", exact=True
            ).click()
            page.locator("#collection-list .collection-row").filter(
                has_text="Renamed collection"
            ).wait_for()
            renamed = httpx.get(url + "/api/v1/collections").json()["items"][0]
            assert renamed["name"] == "Renamed collection" and renamed["type"] == "mixed"
            document_id = httpx.get(url + "/api/v1/documents").json()["items"][0]["id"]
            page.goto(url + f"/viewer/{document_id}?query=Python")
            expect(page.locator("#viewer-text mark")).to_have_text("Python")
            for _ in range(50):
                rows = httpx.get(url + "/api/v1/operations").json()["items"]
                if all(row["status"] not in {"queued", "running"} for row in rows):
                    break
                time.sleep(0.1)
            for number in range(21):
                response = httpx.post(
                    url + "/api/v1/documents",
                    json={"title": f"Page {number}", "text": "paging example"},
                )
                assert response.status_code == 201
            page.goto(url)
            expect(page.locator("#document-list a")).to_have_count(20)
            page.locator("#document-list-pages").get_by_role(
                "button", name="Next", exact=True
            ).click()
            expect(page.locator("#document-list a")).to_have_count(2)
            assert not failures
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
