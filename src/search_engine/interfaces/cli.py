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
    from filelock import FileLock

    from search_engine.config import load_settings
    from search_engine.infrastructure.database import Database

    settings = load_settings()
    settings.database.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(settings.database) + ".lock", timeout=0):
        Database(settings.database, settings.storage.busy_timeout_ms)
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


web = typer.Typer(help="Manage configured web resources")
operation = typer.Typer(help="Inspect and cancel background operations")
app.add_typer(web, name="web")
app.add_typer(operation, name="operation")


@web.command("add")
def web_add(url: str, type: str = "page"):
    display(request("POST", "/web-resources", json={"url": url, "type": type}), True)


@web.command("list")
def web_list():
    display(request("GET", "/web-resources"), True)


@web.command("refresh")
def web_refresh(resource_id: int):
    display(request("POST", f"/web-resources/{resource_id}/refresh"), True)


@web.command("delete")
def web_delete(resource_id: int):
    request("DELETE", f"/web-resources/{resource_id}")


@operation.command("list")
def operation_list():
    display(request("GET", "/operations"), True)


@operation.command("cancel")
def operation_cancel(operation_id: int):
    request("POST", f"/operations/{operation_id}/cancel")


@collection.command("delete")
def collection_delete(
    collection_id: int, exclusive: bool = False, shared: bool = False, confirm: bool = False
):
    """Delete collection; optional global document deletion requires explicit flags."""
    request(
        "DELETE",
        f"/collections/{collection_id}",
        params={"exclusive": exclusive, "shared": shared, "confirm": confirm},
    )


@collection.command("impact")
def collection_impact(collection_id: int):
    display(request("GET", f"/collections/{collection_id}/impact"), True)


@collection.command("web-add")
def collection_web_add(collection_id: int, resource_id: int):
    request("PUT", f"/collections/{collection_id}/web-resources/{resource_id}")


@collection.command("web-remove")
def collection_web_remove(collection_id: int, resource_id: int):
    request("DELETE", f"/collections/{collection_id}/web-resources/{resource_id}")


@operation.command("show")
def operation_show(operation_id: int):
    display(request("GET", f"/operations/{operation_id}"), True)


@activity.command("clear")
def activity_clear():
    request("DELETE", "/activities")


@web.command("refresh-all")
def web_refresh_all():
    display(request("POST", "/web-resources/refresh", json={}), True)


@app.command("live-search")
def live_search(query: str, source: str = "all", mode: str = "or"):
    display(
        request(
            "POST",
            "/search/live",
            json={"query": query, "source": source, "mode": mode, "generate_answer": False},
        ),
        True,
    )
