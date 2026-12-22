"""HTTP-backed command line for the shared local application."""

import json
import os
from pathlib import Path

import httpx
import typer

from search_engine.config import load_settings

app = typer.Typer(help="Local Mini Search Engine")
document = typer.Typer()
collection = typer.Typer()
index = typer.Typer()
activity = typer.Typer()
app.add_typer(document, name="document")
app.add_typer(collection, name="collection")
app.add_typer(index, name="index")
app.add_typer(activity, name="activity")
BASE = os.environ.get("SEARCH_API_URL", "http://127.0.0.1:8000").rstrip("/") + "/api/v1"


def request(method: str, path: str, **kwargs):
    try:
        settings = load_settings()
        base = os.environ.get("SEARCH_API_URL", settings.cli.api_url).rstrip("/") + "/api/v1"
        response = httpx.request(
            method, base + path, timeout=settings.cli.timeout_seconds, **kwargs
        )
        if response.is_error:
            try:
                detail = response.json()
                typer.echo(detail.get("message", str(detail)), err=True)
            except ValueError:
                typer.echo(response.text, err=True)
            raise typer.Exit(1)
        return response.json() if response.content else None
    except httpx.RequestError as exc:
        typer.echo(f"Server unavailable: {exc}", err=True)
        raise typer.Exit(1) from exc


def display(value, as_json: bool):
    if as_json:
        typer.echo(json.dumps(value, ensure_ascii=False, indent=2))
    else:
        typer.echo(json.dumps(value, ensure_ascii=False, indent=2))


@app.command()
def serve(host: str | None = None, port: int | None = None):
    """Start the localhost application and browser interface."""
    settings = load_settings()
    host = host or settings.server.host
    port = port or settings.server.port
    if host != "127.0.0.1":
        raise typer.BadParameter("Only 127.0.0.1 is supported")
    import uvicorn

    uvicorn.run(
        "search_engine.interfaces.api:app",
        host=host,
        port=port,
        workers=1,
        log_level=settings.server.log_level,
    )


@app.command()
def setup():
    """Initialize the database without adding demo content."""
    from search_engine.config import load_settings
    from search_engine.infrastructure.database import Database

    Database(load_settings().database)
    typer.echo("Database initialized")


@document.command("add")
def document_add(path: Path, title: str = "", as_json: bool = typer.Option(False, "--json")):
    """Upload a TXT, PDF or DOCX file."""
    if not path.is_file():
        typer.echo("File not found", err=True)
        raise typer.Exit(1)
    with path.open("rb") as stream:
        display(request("POST", "/documents/upload", files={"file": (path.name, stream)}), as_json)


@document.command("list")
def document_list(as_json: bool = typer.Option(False, "--json")):
    display(request("GET", "/documents"), as_json)


@document.command("show")
def document_show(document_id: int, as_json: bool = typer.Option(False, "--json")):
    display(request("GET", f"/documents/{document_id}"), as_json)


@document.command("edit")
def document_edit(
    document_id: int, path: Path, title: str = "", as_json: bool = typer.Option(False, "--json")
):
    if not path.is_file():
        typer.echo("File not found", err=True)
        raise typer.Exit(1)
    display(
        request(
            "PUT",
            f"/documents/{document_id}",
            json={"title": title or path.stem, "text": path.read_text()},
        ),
        as_json,
    )


@document.command("delete")
def document_delete(document_id: int):
    request("DELETE", f"/documents/{document_id}")
    typer.echo("Deleted")


collection_option = typer.Option([], "--collection")


@app.command()
def search(
    query: str,
    ai: bool = typer.Option(True, "--ai/--no-ai"),
    mode: str = "or",
    source: str = "all",
    collection_id: list[int] = collection_option,
    as_json: bool = typer.Option(False, "--json"),
):
    display(
        request(
            "POST",
            "/search",
            json={
                "query": query,
                "mode": mode,
                "source": source,
                "collections": collection_id,
                "generate_answer": ai,
            },
        ),
        as_json,
    )


@collection.command("create")
def collection_create(name: str, type: str = "mixed"):
    display(request("POST", "/collections", json={"name": name, "type": type}), True)


@collection.command("list")
def collection_list():
    display(request("GET", "/collections"), True)


@collection.command("add")
def collection_add(collection_id: int, document_id: int):
    request("PUT", f"/collections/{collection_id}/documents/{document_id}")
    typer.echo("Added")


@collection.command("remove")
def collection_remove(collection_id: int, document_id: int):
    request("DELETE", f"/collections/{collection_id}/documents/{document_id}")
    typer.echo("Removed")


@index.command("build")
def index_build():
    display(request("POST", "/index/rebuild"), True)


@activity.command("list")
def activity_list():
    display(request("GET", "/activities"), True)


@app.command("demo-seed")
def demo_seed():
    """Create independent demonstration documents and a uniquely named collection."""
    from datetime import UTC, datetime

    result = request(
        "POST",
        "/collections",
        json={"name": "Demo " + datetime.now(UTC).isoformat(), "type": "local"},
    )
    collection_id = result["id"]
    examples = [
        (
            "Python",
            "Python supports modules, dataclasses and protocols. Testing protects invariants.",
        ),
        (
            "Testing",
            "Python testing includes unit, integration and end-to-end tests. A positional inverted index supports phrase search.",
        ),
    ]
    for title, text in examples:
        document = request("POST", "/documents", json={"title": title, "text": text})
        request("PUT", f"/collections/{collection_id}/documents/{document['id']}")
    display(result, True)
