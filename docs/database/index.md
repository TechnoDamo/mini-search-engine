# Database reference

The schema has six logical groups inside one SQLite database. Collections and memberships are blue, extracted content green, web resources amber, postings purple, operation/activity history pink, and migration state grey. Every entity ID uses SQLite AUTOINCREMENT so a deleted ID is not reused.

![Actual tables, columns, keys and references](../assets/diagrams/schema.svg)

This editable SVG is generated from the migration by `python scripts/generate_diagrams.py`. It shows actual keys rather than a speculative data model. The positional postings primary key `(document_id, position)` supports document replacement; `idx_postings_term(term_id, document_id, position)` supports term retrieval. `EXPLAIN QUERY PLAN` coverage verifies the latter access path.

Connections enable foreign keys and a configured busy timeout. WAL permits a reader to retain its committed snapshot while another connection writes. Mutating use cases own one Unit of Work; repositories do not commit independently. Token count is a deliberate derived field updated with text and postings. Variable operation payloads use JSON; memberships and postings remain relational.
