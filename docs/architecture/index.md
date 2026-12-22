# Architecture overview

The application is a modular monolith. Both interfaces call the same FastAPI service layer; domain algorithms remain independent from transport and storage. Infrastructure adapters implement contracts owned by the application.

![Modular monolith and dependency direction](../assets/diagrams/architecture.svg)

Document text, postings and activity are written in one transaction. Search reads scope, postings, ranking inputs and snippets in one read transaction. Each document has a stable integer ID. A document may be referenced by several collections without duplicating its postings.

## Architecture topics

- [Object model and dependency decisions](object-model.md) explains entities, immutable values, Protocols and dependency injection.
- [Workflow sequences](sequences.md) shows search, indexing, refresh, cancellation, recovery and testing.
- [Web acquisition and maintenance](web-and-worker.md) covers crawler safety, the FIFO worker and transactional publication.
- [Repository map](repository.md) locates the implementation and tests within the layered source tree.

The figures are editable SVG files in `docs/assets/diagrams/`. Regenerate this overview and the design figures with `uv run --frozen --no-editable python scripts/generate_design_diagrams.py`.
