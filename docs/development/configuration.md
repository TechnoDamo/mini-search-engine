# Configuration

`config.toml` is the visible, non-secret configuration. Values are validated at startup. Restart the application after edits. Precedence is process environment > `.env` > TOML > code defaults. Nested overrides use double underscores, e.g. `SEARCH_SERVER__PORT=8765` or `SEARCH_LLM__TOP_K=5`. `SEARCH_DATABASE` overrides the database path. The legacy CLI override `SEARCH_API_URL` is also accepted.

| Section | Working settings |
| --- | --- |
| `server` | localhost host, port, Uvicorn log level |
| `storage` | SQLite busy timeout in milliseconds |
| `documents` | maximum upload bytes |
| `operations` | queue capacity and worker polling |
| `cli` | HTTP API URL and request timeout |
| `ranking` | BM25 \(k_1\) and \(b\), snippet target length |
| `llm` | enabled flag, concurrency, provider/interface, model, base URL, timeout, prompt override, context selection and budget |
| `llm.parameters` | provider request parameters including JSON response format, temperature and output limit |

`server.host` is restricted to 127.0.0.1. WAL, foreign keys, a single maintenance worker and lack of automatic retries are mandatory behavior, not user toggles. Provider/interface/key-variable fields accept only currently implemented values rather than silently pretending unsupported adapters exist. The key itself belongs only in local `.env` or the process environment as `ROUTERAI_API_KEY`.

The CLI's serve flags override configured host/port when supplied. To change server port, update the CLI API URL too. Explicit flags must specify a valid port.

## Optional RouterAI setup

From the repository root, run:

```sh
uv run --frozen --no-editable search-engine configure-ai
```

Paste the key at the hidden `RouterAI API key:` prompt. The command creates or replaces only `ROUTERAI_API_KEY` in `.env`, preserves other lines, applies owner-only file permissions, and never echoes the key. Restart the server afterward. Run the same command to replace the key. Do not supply the key as a shell argument because arguments may be retained in shell history or process listings.

AI generation is optional. Ordinary search works without this command; disable generation explicitly with `--no-ai` or the browser checkbox.

`crawler` configures concurrency, depth, page/response size, redirect count and request timeout. Robots checking, public-address restriction and redirect scope validation are mandatory invariants. Graceful shutdown cooperatively stops the worker and waits for bounded in-flight acquisition.
