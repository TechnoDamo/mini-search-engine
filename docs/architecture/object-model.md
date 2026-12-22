# Object model and dependency decisions

Document, Collection, WebResource, Operation and ActivityEvent are dataclass entities. Equality compares exact entity type and immutable integer ID, rather than comparing mutable text or attributes. Thus two documents with identical content remain distinct, and a collection references document identity without duplicating postings.

TokenOccurrence, TextSpan, SearchQuery and SearchResult are immutable dataclass values. A span represents half-open original Unicode code-point offsets; browser code converts text to code points before highlighting. SearchMode is a string enum. External request validation uses Pydantic independently from these domain values.

The LLMProvider contract belongs to the application. OpenAICompatibleProvider implements it using HTTPX and is passed into AnswerGenerationService by the API composition function. Controlled providers test citation rules without network. The web crawler similarly receives an injected fetcher, allowing deterministic robots, failure and refresh tests.

Database connections are created per Unit of Work. SQLite stores implement application-owned Protocols and own SQL mapping. Core services use those contracts; bootstrap.py constructs the adapters and injects them. Search reads one consistent snapshot while eligibility, scoring and snippets run in application/domain code.

The API creates shared service instances, one mutation lock, one worker and one database process lock. CLI requests go through HTTP to that same composition; the browser never accesses SQLite directly.

![Actual domain class declarations](../assets/diagrams/classes.svg)

![Dependency graph](../assets/diagrams/dependencies.svg)
