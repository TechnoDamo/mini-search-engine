# Requirement traceability

Requirement IDs come from the decision log. Verification refers to tests under `tests/` and commands actually run on 2026-12-22. “Verified” is local evidence; GitHub-hosted checks and release steps remain explicitly marked until completed.

| ID | Requirement | Implementation | Verification | Status |
| --- | --- | --- | --- | --- |
| T01 | Loader, tokenizer, persistent positional inverted index and search service | `infrastructure/extractors.py`, `domain/text.py`, `infrastructure/repositories.py`, `SearchService` | `test_crud_persistence_rebuild`, `test_schema_and_indexes`, `test_index_against_independent_scan` | Verified |
| T02 | Add, edit and remove documents with atomic index maintenance and rebuild | `DocumentService`, `SQLiteDocumentRepository`, `SQLiteIndexStore` | `test_crud_persistence_rebuild`, `test_atomic_rollback`, `test_mutation_lock_rejects_index_changes` | Verified |
| T03 | Multiword OR/AND search and stable ordering | `SearchService`, `domain/text.py` | `test_phrase_and_ties`, Hypothesis `test_index_against_independent_scan` | Verified |
| T04 | Result context | `domain/text.py::snippet`, `SearchResult`, shared viewer | `test_snippet_matches_exhaustive_window_oracle`, `test_browser_document_search_and_worker` | Verified |
| T05 | CLI and browser sharing services/storage | Typer HTTP client, FastAPI, vanilla browser | `test_cli_and_server_share_database`, `test_shared_http_workflow`, `test_browser_document_search_and_worker` | Verified |
| T06 | Documented tokenization and multi-size profiling | `domain/text.py`, `benchmarks/profile_search.py` | `test_unicode_offsets`, `test_original_spans_are_ordered`; fresh cProfile at 10/100/500 documents | Verified |
| T07 | Edge cases and full-scan comparison | Managed text validation and lexical retrieval | `test_upload_and_validation`, `test_invalid_unicode_is_rejected`, `test_crud_persistence_rebuild`, `test_index_against_independent_scan` | Verified |
| G01 | Working core, errors, persistence and demo initialization | SQLite migrations, setup/demo commands, message catalog | `test_api_restart_preserves_shared_data`, `test_schema_invariants.py`, CLI E2E | Verified |
| G02 | Two interfaces, help, validation, clear errors and nonzero exits | `interfaces/cli.py`, `interfaces/api.py` | CLI E2E including missing file and `configure-ai` hidden credential setup; API 404/409/422 tests; browser E2E | Verified |
| G03 | Domain/application/storage/UI separation and offline core | Layered packages and constructor injection | Unit tests without HTTP/network; composition in `bootstrap.py` | Verified |
| G04 | Identity, immutable values, invariants and replaceable dependencies | `domain/models.py`, application Protocols, SQL triggers | `test_identity.py`, `test_schema_invariants.py`, controlled fetcher/provider tests | Verified |
| G05 | Suitable data structures and explained operation costs | Posting maps/sets, recursive CTEs, indexed SQLite relations | `test_index_against_independent_scan`; algorithm/database documentation | Verified |
| G06 | Package, entry points and no launch on import | `pyproject.toml`, `uv.lock`, installed `search-engine` script | `test_api_import_has_no_storage_side_effect`; locked non-editable install and CLI E2E | Verified |
| G07 | Public typing, mypy, Ruff lint and formatting | Committed tool configuration | Ruff check: passed; Ruff format check: 50 files passed; mypy: 27 source files passed | Verified |
| G08 | Validation, meaningful errors, resource ownership and timeouts | Pydantic contracts, `AppError`, UoW, HTTPX timeouts, process lock | API validation tests, crawler safety tests, `test_process_lock_is_released_after_worker_failure` | Verified |
| G09 | Unit/integration/E2E, fixtures, rollback, recovery and genuine regressions | pytest/Hypothesis and temporary real SQLite | 62 passed plus explicit Chromium test passed; cancellation/restart/rollback failure injection | Verified |
| G10 | Logging and meaningful operation/activity history without secrets | `logging`, persistent operation/activity stores | API activity tests, FIFO/recovery tests; worker failure-injection tests | Verified |
| G11 | Reproducible profiler measurement and evidence-based optimization | cProfile benchmark and `benchmarks/results.txt` | 2.012/3.490/6.201 ms per search at 10/100/500 documents; measured scope-query correction documented | Verified |
| G12 | Git branch, meaningful commits, reviewed PR, tag and automated cross-platform checks | Feature branch, PR #1, `v1.0.0`, `.github/workflows/checks.yml` | PR merged with self-review; hosted Ubuntu/Windows/Chromium passed; local macOS passed | Verified; hosted macOS queued at release |
| G13 | Usage walkthrough and key invariant | `docs/development/demo.md`, architecture/algorithm diagrams | Walkthrough covers cross-interface data, error, restart, checks and rollback/cancellation tests | Verified |
| G14 | README, secret-free example, demo, profiling, bug account and submission materials | `README.md`, `.env.example`, `demo/`, `benchmarks/`, development docs | Strict MkDocs build; public repository, merged PR #1, `v1.0.0`, and GitHub Pages verified | Verified |
| E01 | Scope-specific BM25 | `SearchService`, `domain/text.py::bm25` | `test_bm25_reference`, `test_scoped_bm25_uses_all_scoped_documents` | Verified |
| E02 | Exact normalized positional phrases | Positional postings and `phrase_matches` | `test_repeated_phrase`, `test_phrase_and_ties`, property oracle | Verified |
| E04 | Highlighted snippets and full viewer | Original code-point spans, browser UTF-16 conversion | Snippet oracle and real Chromium Unicode viewer test | Verified |
| E06 | Bounded safe crawling, refresh and live search | `infrastructure/crawler.py`, `application/worker.py`, web stores | Robots/SSRF/size tests, refresh rollback/404/redirect/membership tests, live-search integration | Verified |
| Extension | Optional grounded RouterAI answers with safe citations | `application/answers.py`, `infrastructure/llm.py` | `test_answers.py`, `test_offline.py`; real synthetic smoke recorded in `routerai.md` | Verified |
| Exclusions | No OCR, embeddings, morphology, query cache, ORM or Docker | Explicit lexical/SQLite implementation | Blank PDF rejection and configuration/code review | Verified |

## Current verification evidence

- Locked non-editable suite: **63 passed, 1 skipped**; the skip is the explicitly gated Chromium test.
- Real Chromium run with `RUN_BROWSER_TESTS=1`: **1 passed**.
- Ruff lint and formatting: passed for `src`, `tests`, `scripts`, and `benchmarks`.
- mypy: passed for 27 source files.
- MkDocs strict build: passed; generated reference documentation comes from installed source.
- RouterAI `openai/gpt-6.1-terra` reviews: M1 0.7469 RUB, M2 0.9202 RUB, and M3 0.8111 RUB; findings resolved with regression tests or clarified evidence. Details are in `routerai.md`.
- PR #1 merged with documented self-review; release `v1.0.0` and GitHub Pages are recorded in `status.md`. Hosted Ubuntu/Windows/Chromium passed; hosted macOS was queued at release, while local macOS verification passed.
