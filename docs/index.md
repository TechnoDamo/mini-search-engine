# Mini Search Engine

A local-first search application for managed TXT, PDF and DOCX documents, collections and configured websites. It provides a persistent positional index, OR, AND and exact-phrase retrieval, scope-specific BM25 ranking, highlighted snippets and optional grounded RouterAI answers.

## Copy, paste and run on macOS or Linux

Git and curl are the only prerequisites. This installs uv when needed, creates the locked Python environment, initializes demo data, asks for an optional RouterAI key through a hidden prompt, and starts the application:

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

Paste the RouterAI key at the prompt and press Enter. The input is hidden and stored only in the Git-ignored `.env` file. For local search without AI, skip `configure-ai`, uncheck AI in the browser, or add `--no-ai` to CLI searches.

Leave the server running in this terminal and open <http://127.0.0.1:8000>. Use **another terminal** for CLI commands:

```sh
cd mini-search-engine
uv run --frozen --no-editable search-engine document add demo/python.txt --title "Python notes"
uv run --frozen --no-editable search-engine search "python testing" --mode and
```

To enter or replace the AI key later, run `uv run --frozen --no-editable search-engine configure-ai` and restart the server. Press Ctrl+C in the server terminal to stop it.

## Documentation map

- [Architecture](architecture/index.md): layers, domain model, workflows and crawler safety.
- [Search and ranking](algorithms/index.md): positional retrieval and a worked BM25 example.
- [Database](database/index.md): logical schemas, persistence and transaction boundaries.
- [Configuration](development/configuration.md): reproducible local settings and optional AI.
- [Usage walkthrough](development/demo.md): end-to-end workflow across both interfaces.
- [Verification status](development/status.md) and [requirement traceability](development/traceability.md): implemented behavior and actual check evidence.
- [Python reference](reference/index.md): API documentation generated from the source.
