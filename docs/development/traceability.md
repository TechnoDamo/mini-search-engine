# Requirement traceability

| Area | Implementation | Verification | Status |
| --- | --- | --- | --- |
| Local document add/edit/delete | `application/services.py`, `infrastructure/repositories.py` | `test_core.py`, `test_api.py` | Implemented |
| Persistent custom inverted index | `infrastructure/migrations/001_initial.sql`, `repositories.py` | restart and rebuild integration tests | Implemented |
| OR/AND/phrase and stable ranking | `domain/text.py`, `SearchService` | full-scan property test, phrase tests | Implemented |
| Scope-specific BM25 and snippets | `SearchService`, `domain/text.py` | partial tests | Needs more coverage |
| Collection memberships | `CollectionService` | scope/deletion integration test | Partial |
| TXT/PDF/DOCX extraction | `infrastructure/extractors.py` | TXT API upload test | Needs PDF/DOCX tests |
| Browser, CLI, Swagger | `interfaces/` | HTTP test and CLI help | Partial |
| Web crawl, live search, jobs, LLM | Pending | Pending | Pending |
| CI, profiling, diagrams, PR/tag | Pending | Pending | Pending |

| Optional answer adapter | `infrastructure/llm.py`, `application/answers.py` | `test_answers.py`: controlled HTTP, failure, citations, off | Implemented; real smoke pending |
| Persistent operation transitions | `application/operations.py` | `test_operations.py`: FIFO, cancel, restart | Partial; worker pending |
| Unicode browser spans | `interfaces/static/app.js` | code-point conversion reviewed | Browser E2E pending |
