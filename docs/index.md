# Mini Search Engine

A local-first search application for managed documents.

The current implementation supports TXT/PDF/DOCX upload, atomic text edits and deletion, a persistent custom positional index, OR/AND/phrase retrieval, BM25 ranking, snippets, collection scope, a localhost REST API, a browser page and an HTTP CLI. See [development status](development/status.md) for verified coverage and pending requirements.

Run `uv sync`, then `uv pip install --python .venv/bin/python -e .` if the editable package is not installed, then `search-engine serve`. Open <http://127.0.0.1:8000>. Use `search-engine --help` for commands. The database defaults to `data/search.sqlite3`. Do not expose this server publicly.
