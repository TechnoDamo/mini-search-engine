# Instructor demonstration

1. Install with `uv sync --frozen --no-editable`. Start `search-engine serve`.
2. In another terminal run `search-engine demo-seed` (the equivalent nested command is `search-engine demo seed`). Open the browser Documents section and observe the same documents.
3. Search `python testing` in AND mode. Open a result and navigate highlighted matches. Show OR and phrase mode.
4. Edit a local document in the browser and repeat the CLI search. Explain atomic text/postings/activity replacement.
5. Upload TXT, a text PDF, and DOCX. Invalid file types return structured errors; OCR is not supported.
6. Create a web resource and request refresh. Inspect Operations while the persistent worker runs. Do not promise that a website permits crawling or is reachable.
7. Assign a web resource to a collection; removing an inherited page creates an exclusion specific to that collection.
8. Queue an index rebuild. Inspect the operation result. Restart and show persistent documents/history. Demonstrate cancelled/interrupted transitions with automated tests.
9. Run `pytest`, Ruff, mypy and strict MkDocs. Show the independent full-scan property test, rollback test and cancellation regression.
10. Explain scope statistics and the positional index using source reference and database schema. The README and development status record current limitations.

Real provider smoke is explicit and paid: `uv run --no-editable python scripts/routerai_smoke.py`. It uses synthetic text. Never show `.env`, runtime histories or private documents in a public presentation.
