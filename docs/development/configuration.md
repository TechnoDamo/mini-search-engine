# Configuration

`config.toml` is the visible, non-secret configuration. Values are validated at startup. Restart the application after edits. Precedence is process environment > `.env` > TOML > code defaults. Nested overrides use double underscores, e.g. `SEARCH_SERVER__PORT=8765` or `SEARCH_LLM__TOP_K=5`. `SEARCH_DATABASE` overrides the database path. The legacy CLI override `SEARCH_API_URL` is also accepted.

| Section | Working settings |
| --- | --- |
| `server` | localhost host, port, Uvicorn log level |
| `storage` | SQLite busy timeout in milliseconds |
| `documents` | maximum upload bytes |
| `operations` | queue capacity enforced by OperationService; background worker integration pending |
| `cli` | HTTP API URL and request timeout |
| `ranking` | BM25 k1/b, snippet target length |
| `llm` | enabled flag, concurrency, provider/interface, model, base URL, timeout, prompt override, context selection and budget |
| `llm.parameters` | provider request parameters including JSON response format, temperature and output limit |

`server.host` is restricted to 127.0.0.1. WAL, foreign keys, a single maintenance worker and lack of automatic retries are mandatory behavior, not user toggles. Provider/interface/key-variable fields accept only currently implemented values rather than silently pretending unsupported adapters exist. The key itself belongs only in local `.env` or the process environment as `ROUTERAI_API_KEY`.

The CLI's serve flags override configured host/port when supplied. To change server port, update the CLI API URL too. Explicit flags must specify a valid port.

Crawler configuration (download concurrency, depth/page/response limits, redirects, robots and HTTP timeouts), worker polling and graceful-shutdown controls remain to be implemented with those subsystems. Their absence is unfinished work. They are not silently available through hidden settings.
