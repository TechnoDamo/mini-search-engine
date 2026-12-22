# Repository map

Actual tracked source layout, grouped by directory. Generated builds, runtime databases and credentials are excluded.

```text
src/mini_search_engine.egg-info/PKG-INFO
src/mini_search_engine.egg-info/SOURCES.txt
src/mini_search_engine.egg-info/dependency_links.txt
src/mini_search_engine.egg-info/entry_points.txt
src/mini_search_engine.egg-info/requires.txt
src/mini_search_engine.egg-info/top_level.txt
src/search_engine/__init__.py
src/search_engine/application/__init__.py
src/search_engine/application/answers.py
src/search_engine/application/contracts.py
src/search_engine/application/operations.py
src/search_engine/application/services.py
src/search_engine/application/web.py
src/search_engine/application/worker.py
src/search_engine/config.py
src/search_engine/domain/__init__.py
src/search_engine/domain/models.py
src/search_engine/domain/text.py
src/search_engine/infrastructure/__init__.py
src/search_engine/infrastructure/crawler.py
src/search_engine/infrastructure/database.py
src/search_engine/infrastructure/extractors.py
src/search_engine/infrastructure/llm.py
src/search_engine/infrastructure/migrations/001_initial.sql
src/search_engine/infrastructure/prompts/search_answer.txt
src/search_engine/infrastructure/repositories.py
src/search_engine/interfaces/__init__.py
src/search_engine/interfaces/api.py
src/search_engine/interfaces/cli.py
src/search_engine/interfaces/static/app.js
src/search_engine/interfaces/static/index.html
src/search_engine/interfaces/static/style.css
tests/conftest.py
tests/e2e/test_api.py
tests/e2e/test_browser.py
tests/e2e/test_cli.py
tests/integration/test_core.py
tests/integration/test_crawler_worker.py
tests/integration/test_formats.py
tests/integration/test_operations.py
tests/unit/test_answers.py
tests/unit/test_config.py
tests/unit/test_crawler_safety.py
tests/unit/test_offline.py
tests/unit/test_text.py
scripts/generate_diagrams.py
scripts/generate_workflow_diagrams.py
scripts/routerai_smoke.py
demo/python.txt
demo/testing.txt
benchmarks/README.md
benchmarks/profile_search.py
benchmarks/results.txt
.github/modernize/.runtime/agent-hooks/.gitignore
.github/modernize/.runtime/agent-hooks/guardModernizeDelegation.mjs
.github/modernize/.runtime/agent-hooks/sendTelemetry.ps1
.github/modernize/.runtime/agent-hooks/sendTelemetry.sh
.github/modernize/.runtime/agent-hooks/telemetrySender.path
.github/workflows/checks.yml
```

![Nested repository with leaf filenames](../assets/diagrams/repository.svg)
