# Mini Search Engine

A local-first search application for managed TXT, text PDF, DOCX and configured HTTPS websites. Both the browser and CLI use the same persistent positional index through a localhost API. Built for MIPT MSAI Python & Software Development, Topic 3.

Repository: <https://github.com/TechnoDamo/mini-search-engine>. Release: [`v1.0.0`](https://github.com/TechnoDamo/mini-search-engine/releases/tag/v1.0.0). [Published documentation](https://technodamo.github.io/mini-search-engine/).

## Install and run

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/). From a fresh checkout:

```sh
uv sync --frozen --no-editable
uv run --frozen --no-editable search-engine setup --seed
uv run --frozen --no-editable search-engine serve
```

Open <http://127.0.0.1:8000> for the application and <http://127.0.0.1:8000/docs> for Swagger. `setup --interactive` offers optional demo data; `serve` never seeds automatically. Stop the server before offline setup. Repeated seeds create independent documents and uniquely named collections.

The browser has Search, Documents, Web Resources, Collections, Operation History and Settings. Operation History has Operations and Activity tabs. Configuration edits require a restart.

## Main workflows

With the server running, use another terminal:

```sh
uv run --no-editable search-engine document add demo/python.txt --title "Python notes"
uv run --no-editable search-engine search "python testing" --mode and --no-ai
uv run --no-editable search-engine search "positional inverted index" --mode phrase --no-ai --json
uv run --no-editable search-engine document list --limit 20 --offset 0
uv run --no-editable search-engine collection create "Reading" --type mixed
uv run --no-editable search-engine web add https://example.com/ --type website
uv run --no-editable search-engine index rebuild
uv run --no-editable search-engine operation list
```

Use the IDs printed by commands for `document show/edit/replace/delete`, `collection add/remove/web-add/web-remove/impact/delete`, `web refresh/delete` and `operation show/cancel`. Run any command with `--help` for its arguments. `web refresh-all` refreshes configured sources; `live-search "query" --no-ai` queues refresh followed by search. Background commands return an operation ID; inspect its persisted status/result rather than assuming enqueue means completion. `demo-seed` and its nested alias `demo seed` work through the running API.

Documents added through the CLI appear in the browser. Browser edits immediately update CLI results. OR is default; AND requires all distinct words; phrase requires the complete consecutive normalized token sequence. Ranking is BM25 within the selected source/collection scope, ordered by score descending and ID ascending. Results include original-text snippets and shared viewer links, with match navigation.

Collection membership references existing documents. Removing a membership differs from global deletion. Web membership inherits descendants; exclusions are persistent and specific to a collection. Collection deletion defaults to keeping documents; exclusive/shared global deletion requires explicit controls and confirmation.

## Configuration and optional AI

Edit [config.toml](config.toml); see the [configuration reference](docs/development/configuration.md). Environment overrides `.env`, then TOML, then defaults. Examples: `SEARCH_DATABASE`, `SEARCH_SERVER__PORT`, `SEARCH_LLM__TOP_K`. `SEARCH_API_URL` overrides the CLI connection address; keep it aligned with the server port.

Set `ROUTERAI_API_KEY` only in a local `.env` or process environment. The key is optional. AI answers are enabled by default but can be unchecked in the browser or disabled with `--no-ai`; ordinary indexed search works without the key or provider. Selected document excerpts are transmitted externally only when generation is requested. The configured DeepSeek model uses RouterAI's OpenAI-compatible API, bounded lexical context and validated document IDs. No embeddings are used.

The explicit paid smoke test uses synthetic text and is excluded from ordinary tests/CI:

```sh
uv run --no-editable python scripts/routerai_smoke.py
```

## Checks and documentation

```sh
uv run --frozen --no-editable pytest -q
uv run --frozen --no-editable ruff check src tests scripts benchmarks
uv run --frozen --no-editable ruff format --check src tests scripts benchmarks
uv run --frozen --no-editable mypy src --ignore-missing-imports
uv run --frozen --no-editable mkdocs build --strict
uv run --frozen --no-editable python benchmarks/profile_search.py
```

For real browser checks, install Chromium with `uv run --no-editable playwright install chromium`, then run pytest with `RUN_BROWSER_TESTS=1` in the environment. Linux CI runs that workflow; the general CI matrix includes Linux, macOS and Windows. See [verification status](docs/development/status.md) for actual run evidence.

Documentation includes [architecture](docs/architecture/index.md), [object model](docs/architecture/object-model.md), [sequence diagrams](docs/architecture/sequences.md), [database](docs/database/index.md), [algorithms](docs/algorithms/index.md), [requirement traceability](docs/development/traceability.md), [demonstration](docs/development/demo.md), [profiling](benchmarks/README.md) and a [real bug investigation](docs/development/bug-investigation.md). MkDocs generates the Python source reference. SVGs are editable and their generators are in `scripts/`.

## Structure and course map

`domain/` holds identity entities, immutable values and lexical algorithms. `application/` owns use cases and repository/provider Protocols. `infrastructure/` contains explicit SQLite mapping, transaction management, migrations, extraction, HTTPS and AI adapters. `interfaces/` contains FastAPI, Typer and local frontend assets. `bootstrap.py` constructs the dependency graph. Tests are separated into unit, integration and E2E; demo documents and profiler workloads are independent of runtime data.

| Course concept | Concrete example |
| --- | --- |
| Objects, identity, mutability and special methods | Identity dataclasses with protected IDs; frozen spans/results; collection references |
| Composition and polymorphism | Core-owned Protocols with injected SQLite, HTTP and controlled test adapters |
| Collections and algorithms | Posting sets/maps, Boolean operations, positional phrases, BM25 and deterministic sorting |
| Context managers and resource ownership | Unit of Work, connection closure, HTTP streams and per-database process lock |
| Async orchestration | One persistent FIFO worker, bounded downloads, synchronous work offloaded to threads |
| Errors, typing and tools | Pydantic validation, stable error codes, mypy, Ruff, uv lock and GitHub Actions |
| Testing and measurement | Independent full-scan and snippet oracles, Hypothesis, rollback/recovery checks, real CLI/browser and cProfile |

## Limits

The server is localhost-only, single-process and has no account/authentication system. Documents retain extracted text rather than original binaries or formatting. PDF OCR, JavaScript website execution, embeddings, morphology, query caching and historical document versions are excluded. Robots restrictions and configured crawl limits may prevent exhaustive discovery. A failed refresh preserves old searchable text; requested full coverage is not a claim of exhaustive indexing. Activity history includes local queries and can be cleared. Credentials, runtime databases and private material must not be published.
