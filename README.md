# Mini Search Engine

MIPT MSAI Python & Software Development final project, Topic 3. This is an implementation in progress; see [status](docs/development/status.md) and [traceability](docs/development/traceability.md) for verified coverage.

## Run

Requires Python 3.11 or newer and uv. From this folder:

```sh
uv sync --no-editable
.venv/bin/search-engine serve
```

Open <http://127.0.0.1:8000> for the browser interface or <http://127.0.0.1:8000/docs> for Swagger. In another terminal:

```sh
.venv/bin/search-engine document add sample.txt
.venv/bin/search-engine search "python testing" --mode and
.venv/bin/search-engine index build
```

Both interfaces share the same SQLite database. `search-engine setup` initializes it without demo content. The default file is `data/search.sqlite3`; override it with `SEARCH_DATABASE`. The server binds to 127.0.0.1 only. `ROUTERAI_API_KEY` is reserved for the planned optional answer integration; do not commit `.env`.

## Checks

```sh
.venv/bin/pytest -q
.venv/bin/ruff check src tests
.venv/bin/mypy src --ignore-missing-imports
.venv/bin/mkdocs build --strict
```

The core uses domain values and functions, application services, sqlite3 infrastructure and separate HTTP/CLI/browser interfaces. The custom positional index supports OR, AND and exact normalized phrase search. Documents retain extracted text, not the original files. OCR is unsupported. Configured HTTPS crawling, queued refresh/rebuild, cancellation/recovery and optional RouterAI answers are implemented. The project remains under final specification audit; see development status for remaining gaps.

`SEARCH_API_URL` can point the CLI at another localhost port, for example `http://127.0.0.1:8765`. The local Python 3.14 environment currently needs `uv sync --no-editable`; a fresh locked install includes the browser assets and migration SQL.
