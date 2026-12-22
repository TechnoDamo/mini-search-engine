"""Exercise the real CLI against a live localhost HTTP server."""

import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
from typer.testing import CliRunner

from search_engine.interfaces.cli import app


def test_configure_ai_stores_hidden_local_credential(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("SEARCH_DATABASE=local.sqlite3\nROUTERAI_API_KEY=old\n")
    result = CliRunner().invoke(app, ["configure-ai"], input="new-secret\n")
    assert result.exit_code == 0, result.output
    assert "new-secret" not in result.output
    assert (tmp_path / ".env").read_text() == (
        "SEARCH_DATABASE=local.sqlite3\nROUTERAI_API_KEY=new-secret\n"
    )
    if __import__("os").name == "posix":
        assert (tmp_path / ".env").stat().st_mode & 0o777 == 0o600


def test_cli_and_server_share_database(tmp_path):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    environment = __import__("os").environ.copy()
    environment["SEARCH_API_URL"] = f"http://127.0.0.1:{port}"
    environment["SEARCH_DATABASE"] = str(tmp_path / "cli.sqlite3")
    server = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "search_engine.interfaces.api:create_app",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(30):
            try:
                if (
                    httpx.get(f"http://127.0.0.1:{port}/api/v1/health", timeout=0.2).status_code
                    == 200
                ):
                    break
            except httpx.RequestError:
                time.sleep(0.1)
        else:
            raise AssertionError("Server did not start")
        file = tmp_path / "example.txt"
        file.write_text("python testing")
        add = subprocess.run(
            [str(Path(sys.executable).with_name("search-engine")), "document", "add", str(file)],
            check=False,
            env=environment,
            capture_output=True,
            text=True,
        )
        # Typer app is exposed by the installed entry point, not module execution.
        assert add.returncode == 0
        import json

        documents = httpx.get(f"http://127.0.0.1:{port}/api/v1/documents").json()
        assert documents["total"] == 1 and documents["items"][0]["text"] == "python testing"
        search = subprocess.run(
            [
                str(Path(sys.executable).with_name("search-engine")),
                "search",
                "python testing",
                "--mode",
                "and",
                "--no-ai",
                "--json",
            ],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )
        assert search.returncode == 0, search.stderr
        result = json.loads(search.stdout)
        assert result["total"] == 1 and result["answer"]["status"] == "disabled"
        missing = subprocess.run(
            [
                str(Path(sys.executable).with_name("search-engine")),
                "document",
                "add",
                str(tmp_path / "missing.txt"),
            ],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )
        assert missing.returncode == 1 and "File not found" in missing.stderr

    finally:
        server.terminate()
        server.wait(timeout=5)
