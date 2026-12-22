# RouterAI integration

The official [overview](https://routerai.ru/docs/guides/overview/introduction) and [quickstart](https://routerai.ru/docs/guides/overview/quickstart) document the OpenAI-compatible base URL `https://routerai.ru/api/v1` and `/chat/completions` endpoint. The adapter reads only `ROUTERAI_API_KEY` from the local environment or `.env`; credentials are never included in repository configuration, review payloads or logs.

Search selects context before pagination and sends a bounded excerpt for each selected document. The budget conservatively counts serialized UTF-8 bytes instead of estimating token counts. Invalid or missing citations fail the optional answer and preserve ordinary results. The browser renders plain text and creates document links itself. `--no-ai` disables API calls from CLI searches. Ordinary tests use a controlled HTTP transport.

## Selected application default

The application uses `deepseek/deepseek-v4.1-flash-1214`, selected from the live `/api/v1/models` catalogue with JSON-object response format. This pins a concrete version instead of a changing latest alias.

| Candidate | Catalogue RUB / 1M input | RUB / 1M output | 8K input + 800 output estimate |
| --- | ---: | ---: | ---: |
| DeepSeek V4.1 Flash 1214 | 5.30 | 33.32 | 0.069 |
| GLM 5.3 Flash | 6.36 | 27.87 | 0.073 |
| Qwen3.7 Flash | 3.25 | 14.06 | 0.037 |

Prices are a catalogue snapshot; no cached-input discount or reliability guarantee is assumed. Sources: [DeepSeek](https://routerai.ru/models/deepseek/deepseek-v4.1-flash-1214), [GLM](https://routerai.ru/models/z-ai/glm-5.3-flash), [Qwen](https://routerai.ru/models/qwen/qwen3.7-flash).

## Live smoke evidence

One real call to `deepseek/deepseek-v4.1-flash-1214` using synthetic document ID 7 returned the correct codename Cedar and launch date 15 January 2027, with validated sources `[7]`, in 1.67 seconds. This confirms one successful end-to-end provider/citation path, not a quality benchmark or reliability guarantee. Billing was not queried, so actual cost is not reported.

Repeat explicitly with `uv run --no-editable python scripts/routerai_smoke.py`. This is a paid network test, excluded from pytest and CI.

## Independent milestone reviews

The live catalogue listed `openai/gpt-6.1-terra` at 108.17482 RUB per million input tokens and 540.8741 RUB per million output tokens. Each review was capped at 30,000 input characters and 4,000 completion/reasoning tokens, giving a theoretical maximum of 5.4133 RUB per request. Paid web search was not used.

| Milestone | Input tokens | Output tokens | Reasoning tokens | Reported cost (RUB) | Findings and resolution |
| --- | ---: | ---: | ---: | ---: | --- |
| M1 domain and extraction | 6,215 | 138 | 0 | 0.7469 | ID deletion and nested DOCX tables; both fixed with regression tests |
| M2 API and recovery | 6,767 | 348 | 41 | 0.9202 | Cleanup atomicity and worker-failure lock release; fixed with failure-injection tests |
| M3 documentation and evidence | 4,223 | 655 | 516 | 0.8111 | Demo command wording and profiling-run distinction; both registered CLI aliases verified and documentation clarified |

The reviews supplemented local tests and engineering review; they did not replace them.
