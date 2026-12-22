"""HTTP-backed command line for the shared local application.

Provides Typer commands that delegate all operations to the REST API via HTTPX.
Commands cover documents (add, list, show, edit, replace, delete), collections
(create, list, add, remove, web-add, web-remove, impact, edit, delete), search
(ordinary, live), index (rebuild), web resources (add, list, refresh, refresh-all,
delete), operations (list, show, cancel), activity (list, clear), plus setup,
configure-ai, uninstall, and demo subcommands.
"""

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
    """Render compact human output or the complete machine-readable response."""
    if as_json:
        typer.echo(json.dumps(value, ensure_ascii=False, indent=2))
        return
    if value is None:
        return
    if isinstance(value, dict) and "items" in value:
        typer.echo(f"{value['total']} results (offset {value['offset']})")
        for item in value["items"]:
            label = item.get("title", item.get("name", item.get("type", "Item")))
            identity = item.get("document_id", item.get("id", ""))
            typer.echo(f"#{identity} {label}")
            if "snippet" in item:
                typer.echo(item["snippet"])
        answer = value.get("answer", {})
        if answer.get("text"):
            typer.echo("AI answer: " + answer["text"])
            base = os.environ.get("SEARCH_API_URL", load_settings().cli.api_url).rstrip("/")
            for document_id in answer.get("sources", []):
                typer.echo(f"Source #{document_id}: {base}/viewer/{document_id}")
    else:
        for key, item in value.items():
            typer.echo(f"{key}: {item}")


@app.command("configure-ai")
def configure_ai():
    """Prompt for an LLM provider key and store it in the local, Git-ignored .env file."""
    token = typer.prompt("LLM Provider API key", hide_input=True).strip()
    if not token:
        typer.echo(
            "An LLM Provider API key is required; ordinary search remains available.", err=True
        )
        raise typer.Exit(1)
    path = Path(".env")
    lines = path.read_text().splitlines() if path.exists() else []
    setting = f"ROUTERAI_API_KEY={token}"
    for index, line in enumerate(lines):
        if line.startswith("ROUTERAI_API_KEY="):
            lines[index] = setting
            break
    else:
        lines.append(setting)
    path.write_text("\n".join(lines) + "\n")
    path.chmod(0o600)
    typer.echo("LLM provider key saved to .env. Restart the server to apply it.")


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
        "search_engine.interfaces.api:create_app",
        factory=True,
        host=host,
        port=port,
        workers=1,
        log_level=settings.server.log_level,
        access_log=False,
    )


@app.command()
def setup(seed: bool = False, interactive: bool = False):
    """Initialize storage; optionally seed independently managed demo documents."""
    from filelock import FileLock

    from search_engine.config import load_settings
    from search_engine.infrastructure.database import Database

    settings = load_settings()
    settings.database.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(settings.database) + ".lock", timeout=0):
        Database(settings.database, settings.storage.busy_timeout_ms)
        if interactive and not seed:
            seed = typer.confirm("Create a demonstration collection?", default=False)
        if seed:
            from datetime import UTC, datetime

            from search_engine.bootstrap import build_services

            services = build_services(settings)
            group = services.collections.create("Demo " + datetime.now(UTC).isoformat(), "local")
            for title, text in [
                ("Python", "Python supports dataclasses and protocols."),
                ("Testing", "Python testing protects invariants."),
            ]:
                document = services.documents.save(title, text)
                services.collections.document(group["id"], document["id"])
    typer.echo("Database initialized" + (" with demo data" if seed else ""))


@document.command("add")
def document_add(path: Path, title: str = "", as_json: bool = typer.Option(False, "--json")):
    """Upload a TXT, PDF or DOCX file."""
    if not path.is_file():
        typer.echo("File not found", err=True)
        raise typer.Exit(1)
    with path.open("rb") as stream:
        display(
            request(
                "POST",
                "/documents/upload",
                files={"file": (path.name, stream)},
                data={"title": title} if title else {},
            ),
            as_json,
        )


@document.command("list")
def document_list(
    as_json: bool = typer.Option(False, "--json"),
    limit: int = typer.Option(50, min=1, max=100),
    offset: int = typer.Option(0, min=0),
):
    display(request("GET", "/documents", params={"limit": limit, "offset": offset}), as_json)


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
    limit: int = typer.Option(20, min=1, max=100),
    offset: int = typer.Option(0, min=0),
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
                "limit": limit,
                "offset": offset,
            },
        ),
        as_json,
    )


@collection.command("create")
def collection_create(name: str, type: str = "mixed"):
    display(request("POST", "/collections", json={"name": name, "type": type}), True)


@collection.command("list")
def collection_list(
    limit: int = typer.Option(50, min=1, max=100),
    offset: int = typer.Option(0, min=0),
    as_json: bool = typer.Option(False, "--json"),
):
    display(request("GET", "/collections", params={"limit": limit, "offset": offset}), as_json)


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
def activity_list(
    limit: int = typer.Option(50, min=1, max=100),
    offset: int = typer.Option(0, min=0),
    as_json: bool = typer.Option(False, "--json"),
):
    display(request("GET", "/activities", params={"limit": limit, "offset": offset}), as_json)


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
def web_list(
    limit: int = typer.Option(50, min=1, max=100),
    offset: int = typer.Option(0, min=0),
    as_json: bool = typer.Option(False, "--json"),
):
    display(request("GET", "/web-resources", params={"limit": limit, "offset": offset}), as_json)


@web.command("refresh")
def web_refresh(resource_id: int):
    display(request("POST", f"/web-resources/{resource_id}/refresh"), True)


@web.command("delete")
def web_delete(resource_id: int):
    request("DELETE", f"/web-resources/{resource_id}")


@operation.command("list")
def operation_list(
    limit: int = typer.Option(50, min=1, max=100),
    offset: int = typer.Option(0, min=0),
    as_json: bool = typer.Option(False, "--json"),
):
    display(request("GET", "/operations", params={"limit": limit, "offset": offset}), as_json)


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
def live_search(
    query: str, source: str = "all", mode: str = "or", ai: bool = typer.Option(True, "--ai/--no-ai")
):
    display(
        request(
            "POST",
            "/search/live",
            json={"query": query, "source": source, "mode": mode, "generate_answer": ai},
        ),
        True,
    )


@collection.command("edit")
def collection_edit(collection_id: int, name: str, type: str = "mixed"):
    display(
        request("PUT", f"/collections/{collection_id}", json={"name": name, "type": type}), True
    )


@document.command("replace")
def document_replace(document_id: int, path: Path):
    if not path.is_file():
        typer.echo("File not found", err=True)
        raise typer.Exit(1)
    with path.open("rb") as stream:
        display(
            request(
                "POST", f"/documents/{document_id}/replace", files={"file": (path.name, stream)}
            ),
            True,
        )


demo = typer.Typer(help="Repeatable independent demonstration data")
app.add_typer(demo, name="demo")
demo.command("seed")(demo_seed)
demo.command("rebuild")(index_build)
index.command("rebuild")(index_build)


@app.command("uninstall")
def uninstall():
    """Remove database, environment file and cache directories."""
    import shutil

    from search_engine.config import load_settings

    settings = load_settings()
    path = settings.database
    if path.exists():
        path.unlink()
        typer.echo(f"Removed database: {path}")
    lock = str(path) + ".lock"
    if Path(lock).exists():
        Path(lock).unlink()
    migration_lock = str(path) + ".migration.lock"
    if Path(migration_lock).exists():
        Path(migration_lock).unlink()
    env = Path(".env")
    if env.exists():
        env.unlink()
        typer.echo("Removed .env")
    for cache_dir in [
        Path("__pycache__"),
        Path(".pytest_cache"),
        Path(".mypy_cache"),
        Path(".ruff_cache"),
    ]:
        if cache_dir.exists() and cache_dir.is_dir():
            shutil.rmtree(cache_dir)
            typer.echo(f"Removed cache: {cache_dir}")
    for pattern in ["*.sqlite*", "*.db", "*.db-*"]:
        for f in Path("data").glob(pattern):
            f.unlink()
    typer.echo("Uninstall complete. Run 'setup --seed' to start fresh.")


@demo.command("test-corpus")
def demo_test_corpus():
    """Create a richer test corpus with local documents, collections and demo websites (HTTPBin)."""
    import httpx

    server = os.environ.get("SEARCH_API_URL", "http://127.0.0.1:8000").rstrip("/") + "/api/v1"

    from datetime import UTC, datetime

    now = datetime.now(UTC).isoformat()
    collection = httpx.post(
        f"{server}/collections",
        json={"name": "Test Corpus " + now, "type": "mixed"},
        timeout=10,
    ).json()
    collection_id = collection["id"]
    typer.echo(f"Collection #{collection_id} created")

    titles_texts = [
        (
            "Python Overview",
            "Python is a high-level programming language with dynamic semantics and strong support for modules, dataclasses and protocols.",
        ),
        (
            "Search Indexing",
            "A positional inverted index maps terms to document occurrences with exact character offsets and consecutive-position matching for phrase search.",
        ),
        (
            "BM25 Ranking",
            "BM25 ranks documents by term frequency saturation and document length normalization. Scope statistics include all corpus documents.",
        ),
        (
            "Web Crawling",
            "Website acquisition respects robots.txt, validates public DNS, follows redirects within scope and bounds page size and depth.",
        ),
        (
            "Testing Methodology",
            "Python testing includes unit tests, integration tests with temporary SQLite databases, Hypothesis property tests and end-to-end CLI/browser checks.",
        ),
        (
            "Collection Membership",
            "Collections aggregate local documents and web resources. Web membership is recursive with persistent exclusions that prevent inherited pages.",
        ),
    ]
    for title, text in titles_texts:
        doc = httpx.post(
            f"{server}/documents", json={"title": title, "text": text}, timeout=10
        ).json()
        httpx.put(f"{server}/collections/{collection_id}/documents/{doc['id']}", timeout=10)
        typer.echo(f"  Added document #{doc['id']}: {title}")

    webpage = httpx.get("https://httpbin.org/html", timeout=10).text
    httpx.post(
        f"{server}/documents",
        json={"title": "HTTPBin HTML Sample", "text": webpage},
        timeout=10,
    )
    typer.echo("  Added HTTPBin HTML sample")

    typer.echo(f"Test corpus ready in collection #{collection_id}. Run:")
    typer.echo(
        f"  uv run search-engine search 'python testing' --mode and --collection {collection_id}"
    )
    typer.echo("  uv run search-engine search 'positional inverted index' --mode phrase")
