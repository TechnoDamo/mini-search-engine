# RouterAI integration

The official [overview](https://routerai.ru/docs/guides/overview/introduction) and [quickstart](https://routerai.ru/docs/guides/overview/quickstart) document the OpenAI-compatible base URL `https://routerai.ru/api/v1` and `/chat/completions` endpoint. The quickstart currently shows `openai/gpt-6.1-sol` as an example model. This is documentation evidence, not an authenticated account model-availability check.

The adapter reads only `ROUTERAI_API_KEY` from the local environment or `.env`. The `model` field remains empty pending selection and authenticated availability verification. Do not paste the key into chat or documentation.

Search selects context before pagination and sends a bounded excerpt for each selected document. The current budget conservatively counts serialized UTF-8 bytes instead of estimating token counts. Invalid or missing citations fail the optional answer and preserve ordinary results. The browser renders plain text and creates document links itself. `--no-ai` disables API calls from CLI searches. Real provider testing is still pending; ordinary tests use a controlled HTTP transport.
