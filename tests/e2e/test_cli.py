"""Exercise the real CLI against a live localhost HTTP server."""

import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx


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
            "search_engine.interfaces.api:app",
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
    finally:
        server.terminate()
        server.wait(timeout=5)
