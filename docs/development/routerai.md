# RouterAI integration

The official [overview](https://routerai.ru/docs/guides/overview/introduction) and [quickstart](https://routerai.ru/docs/guides/overview/quickstart) document the OpenAI-compatible base URL `https://routerai.ru/api/v1` and `/chat/completions` endpoint. The quickstart currently shows `openai/gpt-6.1-sol` as an example model. This is documentation evidence, not an authenticated account model-availability check.

The adapter reads only `ROUTERAI_API_KEY` from the local environment or `.env`. The `model` field remains empty pending selection and authenticated availability verification. Do not paste the key into chat or documentation.

Search selects context before pagination and sends a bounded excerpt for each selected document. The current budget conservatively counts serialized UTF-8 bytes instead of estimating token counts. Invalid or missing citations fail the optional answer and preserve ordinary results. The browser renders plain text and creates document links itself. `--no-ai` disables API calls from CLI searches. Real provider testing is still pending; ordinary tests use a controlled HTTP transport.


## Selected default

Selected `deepseek/deepseek-v4.1-flash-1214` from the live RouterAI `/api/v1/models` catalogue, with JSON-object response format. This pins a concrete version instead of a changing latest alias. It supports the existing OpenAI-compatible Chat Completions interface and advertises structured outputs. This is a provisional engineering selection; task-specific quality has not been measured without an authorized local key.

| Candidate | Catalogue RUB / 1M input | RUB / 1M output | 8K input + 800 output estimate |
| --- | ---: | ---: | ---: |
| DeepSeek V4.1 Flash 1214 | 5.30 | 33.32 | 0.069 |
| GLM 5.3 Flash | 6.36 | 27.87 | 0.073 |
| Qwen3.7 Flash | 3.25 | 14.06 | 0.037 |

Prices are a current catalogue snapshot; routing, provider availability, reasoning output and exchange rates can change the bill. Qwen3.7 Flash has tiered rates above 32K input. No cached-input discount is assumed. DeepSeek's model page lists 46 providers, GLM 38, Qwen one; these are availability options, not measured uptime. GLM is the comparison candidate; Qwen is the lower-cost candidate. No claim that DeepSeek has the best answer quality until a grounded-answer evaluation is run.

Sources: [DeepSeek](https://routerai.ru/models/deepseek/deepseek-v4.1-flash-1214), [GLM](https://routerai.ru/models/z-ai/glm-5.3-flash), [Qwen](https://routerai.ru/models/qwen/qwen3.7-flash). Live testing remains blocked on a `ROUTERAI_API_KEY` in this project's local environment or `.env`. No key is present at the time of configuration.

## Live smoke evidence

The user supplied and authorized a local training key. It was moved from `.env.example` to ignored `.env`; the tracked example was restored to a blank credential. One real call to `deepseek/deepseek-v4.1-flash-1214` using synthetic document ID 7 returned the correct codename Cedar and launch date 15 January 2027, with validated sources `[7]`, in 1.67 seconds. This confirms one successful end-to-end provider/citation path, not a quality benchmark or reliability guarantee. Billing was not queried, so actual cost is not reported.

Repeat explicitly with `PYTHONPATH=src .venv/bin/python scripts/routerai_smoke.py`. This is a paid network test, excluded from pytest and CI.
