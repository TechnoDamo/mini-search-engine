# Architecture

```mermaid
flowchart LR
  Browser[Browser] --> API[FastAPI]
  CLI[Typer CLI] --> API
  API --> Services[Application services]
  Services --> Domain[Tokenizer / Boolean / BM25]
  Services --> UoW[SQLite Unit of Work]
  UoW --> DB[(SQLite WAL)]
```

Document text, postings and activity are written in one transaction. Search reads scope, postings, ranking inputs and snippets in one read transaction. Each document has a stable integer ID. A document may be referenced by several collections without duplicating its postings.
