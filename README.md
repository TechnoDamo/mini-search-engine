# Mini Search Engine

A local-first search application for managed TXT, text PDF, DOCX and configured HTTPS websites. Both the browser and CLI use the same persistent positional index through a localhost API. Built for MIPT MSAI Python & Software Development, Topic 3.

## Copy, paste and run on macOS or Linux

Git and curl are the only prerequisites. This block installs [uv](https://docs.astral.sh/uv/) when it is absent, installs the locked project and Python environment, creates demo data, asks for a RouterAI key with hidden input, and starts the server:

```sh
git clone https://github.com/TechnoDamo/mini-search-engine.git
cd mini-search-engine
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
uv sync --frozen --no-editable
uv run --frozen --no-editable search-engine setup --seed
uv run --frozen --no-editable search-engine configure-ai
uv run --frozen --no-editable search-engine serve
```

At `LLM Provider API key:`, paste your key and press Enter. The key is not echoed or placed in shell history; it is saved only in the local, Git-ignored `.env` file. To use ordinary search without AI, omit `configure-ai` and use `--no-ai` for CLI searches or uncheck AI in the browser.

Leave this terminal running. Open <http://127.0.0.1:8000> for the application and <http://127.0.0.1:8000/docs> for Swagger. Press Ctrl+C to stop the server.

To configure or replace the AI key later, run this command by itself and restart the server:

```sh
uv run --frozen --no-editable search-engine configure-ai
```

Repository: <https://github.com/TechnoDamo/mini-search-engine>. Release: [`v1.0.0`](https://github.com/TechnoDamo/mini-search-engine/releases/tag/v1.0.0). [Published documentation](https://technodamo.github.io/mini-search-engine/).

The browser has Search, Documents, Web Resources, Collections, Operation History and Settings. Operation History has Operations and Activity tabs. Configuration edits require a restart. Repeated seeds create independent documents and uniquely named collections.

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

## Uninstall

To remove the database, local `.env`, and cache directories:

```sh
uv run --frozen --no-editable search-engine uninstall
```

This deletes `data/search.sqlite3`, process lock files, `.env`, and Python bytecode/pytest/mypy/Ruff caches. Run `setup --seed` afterward for a fresh environment.

## Test corpus

With the server running in one terminal, create a richer collection with six topical documents plus a live HTTPBin sample:

```sh
uv run --frozen --no-editable search-engine demo test-corpus
```

Then search the collection:

```sh
uv run --frozen --no-editable search-engine search "python testing" --mode and --collection <id>
uv run --frozen --no-editable search-engine search "positional inverted index" --mode phrase
```

## Configuration and optional AI

Edit [config.toml](config.toml); see the [configuration reference](docs/development/configuration.md). Environment overrides `.env`, then TOML, then defaults. Examples: `SEARCH_DATABASE`, `SEARCH_SERVER__PORT`, `SEARCH_LLM__TOP_K`. `SEARCH_API_URL` overrides the CLI connection address; keep it aligned with the server port.

Run `uv run --frozen --no-editable search-engine configure-ai` to enter an LLM provider API key (`ROUTERAI_API_KEY`) through a hidden prompt. It creates or updates only that setting in `.env` with owner-only file permissions. Restart the server after setting the key. The key is optional — ordinary search works without it; use `--no-ai` or uncheck AI in the browser to disable generation. Selected document excerpts are transmitted externally only when generation is requested.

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

## Project structure

```
domain/        Entity identities, immutable values, lexical algorithms
application/   Use cases and Provider/Repository Protocols
infrastructure/ SQLite stores, migrations, HTTPX fetcher, RouterAI adapter
interfaces/    FastAPI, Typer CLI, vanilla frontend assets
bootstrap.py   Constructor injection and dependency graph
tests/         unit/, integration/, e2e/ with temporary real databases
scripts/       SVG generators, smoke test, profiling workload
```

![Layered application architecture](docs/assets/diagrams/architecture.svg)

![Repository tree](docs/assets/diagrams/repository.svg)

## Limits

The server is localhost-only, single-process and has no account/authentication system. Documents retain extracted text rather than original binaries or formatting. PDF OCR, JavaScript website execution, embeddings, morphology, query caching and historical document versions are excluded. Robots restrictions and configured crawl limits may prevent exhaustive discovery. A failed refresh preserves old searchable text; requested full coverage is not a claim of exhaustive indexing. Activity history includes local queries and can be cleared. Credentials, runtime databases and private material must not be published.
