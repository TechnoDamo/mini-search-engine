# Usage walkthrough

1. Follow the copy-and-paste setup on the documentation home page. Run `uv run --frozen --no-editable search-engine configure-ai` to enter an optional LLM provider API key. Start `uv run --frozen --no-editable search-engine serve` and leave that terminal open.
2. In another terminal run `uv run --frozen --no-editable search-engine demo test-corpus` (or `demo-seed` for minimal data). Open the browser Documents section and observe the same documents.
3. Search all documents for `python testing` in AND mode. Open a result and navigate highlighted matches. Repeat in OR and phrase mode.
4. Edit a local document in the browser and repeat the CLI search. Atomic text/postings/activity replacement is explained in the architecture documentation.
5. Upload TXT, a text PDF, and DOCX. Invalid file types produce structured errors; OCR is not supported.
6. Create a web resource and request refresh. Inspect Operations while the persistent worker runs.
7. Assign a web resource to a collection; removing an inherited page creates an exclusion specific to that collection.
8. Queue an index rebuild. Inspect the operation result. Restart the server and confirm documents and history persist. Cancellation and interrupted transitions are verified by automated tests.
9. Run `pytest`, Ruff, mypy and strict MkDocs. The automated test suite includes an independent full-scan property test, a rollback test, and a cancellation regression test.
10. Scope statistics and the positional index are described in the source reference and database schema pages.

The real provider smoke test is explicit and paid: `uv run --no-editable python scripts/routerai_smoke.py`. It uses synthetic text. Never include `.env` contents, runtime histories or private documents in public output.