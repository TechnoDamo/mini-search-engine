"""Generate editable UML-style sequence figures for implemented workflows."""

from html import escape
from pathlib import Path

from diagram_style import themed_svg

DESTINATION = Path(__file__).resolve().parents[1] / "docs/assets/diagrams"


def sequence(name, title, actors, messages):
    width = 1200
    height = 130 + len(messages) * 55
    xs = [80 + i * (1040 / max(1, len(actors) - 1)) for i in range(len(actors))]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><title>{escape(title)}</title><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8" fill="#315b9e"/></marker></defs><rect width="100%" height="100%" fill="#f8fafc"/><g font-family="system-ui" fill="#172033"><text x="25" y="28" font-size="20" font-weight="600">{escape(title)}</text>'
    ]
    for x, actor in zip(xs, actors, strict=True):
        parts.append(
            f'<rect x="{x - 65}" y="45" width="130" height="35" rx="5" fill="#e1edff" stroke="#8da3bd"/><text x="{x}" y="67" font-size="13" text-anchor="middle">{escape(actor)}</text><line x1="{x}" y1="80" x2="{x}" y2="{height - 15}" stroke="#a5afbd" stroke-dasharray="5 4"/>'
        )
    for index, (source, target, label, kind) in enumerate(messages):
        y = 110 + index * 55
        if kind == "note":
            parts.append(
                f'<rect x="20" y="{y - 20}" width="1160" height="35" fill="#fff0d4" stroke="#c7b894"/><text x="35" y="{y + 2}" font-size="13">{escape(label)}</text>'
            )
            continue
        x1, x2 = xs[source], xs[target]
        dash = 'stroke-dasharray="6 3"' if kind == "return" else ""
        parts.append(
            f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="#315b9e" {dash} marker-end="url(#arrow)"/><text x="{(x1 + x2) / 2}" y="{y - 8}" text-anchor="middle" font-size="12">{escape(label)}</text>'
        )
    parts.append("</g></svg>")
    (DESTINATION / f"{name}.svg").write_text(themed_svg("\n".join(parts)))


def main():
    sequence(
        "search",
        "Search: snapshot, ranking, optional answer",
        ["CLI / browser", "FastAPI", "SearchService", "SQLite", "Answer service"],
        [
            (0, 1, "POST /search", "call"),
            (1, 2, "search(query, scope, limit, offset)", "call"),
            (2, 3, "BEGIN read; scope, postings, text", "call"),
            (3, 2, "consistent committed snapshot", "return"),
            (
                0,
                0,
                "loop: distinct terms → eligibility / phrase → scoped BM25 → stable sort",
                "note",
            ),
            (2, 3, "release read; write search activity", "call"),
            (2, 1, "page + pre-pagination top-K context", "return"),
            (
                0,
                0,
                "opt: requested and enabled → bounded context → provider → validate citation IDs",
                "note",
            ),
            (1, 4, "generate(query, context, requested)", "call"),
            (4, 1, "generated / skipped / failed; ordinary results retained", "return"),
            (1, 0, "results and safe viewer links", "return"),
        ],
    )
    sequence(
        "document",
        "Document add / edit / replace / delete",
        ["Interface", "DocumentService", "Repository", "SQLite"],
        [
            (0, 1, "validated extracted text / document ID", "call"),
            (
                0,
                0,
                "preprocess outside transaction: tokenize with original code-point spans",
                "note",
            ),
            (1, 2, "acquire mutation lock; BEGIN IMMEDIATE", "call"),
            (2, 3, "save text / replace postings / token count", "call"),
            (2, 3, "write mutation activity", "call"),
            (0, 0, "alt: exception → ROLLBACK; success → COMMIT; release lock", "note"),
            (3, 1, "atomic new document version", "return"),
            (1, 0, "entity or structured error", "return"),
        ],
    )
    sequence(
        "refresh",
        "Refresh: stage network content, publish one website",
        ["API", "OperationService", "Worker", "Crawler", "SQLite"],
        [
            (0, 1, "enqueue refresh", "call"),
            (1, 4, "persist queued operation", "call"),
            (1, 0, "202 operation_id", "return"),
            (2, 1, "claim oldest queued row", "call"),
            (2, 3, "robots; bounded HTTPS crawl", "call"),
            (
                0,
                0,
                "loop: public DNS → pinned connection → redirects revalidated → extract outside writes",
                "note",
            ),
            (3, 2, "staged pages / page errors / limits", "return"),
            (2, 4, "BEGIN IMMEDIATE; check cancelling status", "call"),
            (
                0,
                0,
                "alt: cancelled → no publish; otherwise publish text + postings + aliases atomically",
                "note",
            ),
            (2, 4, "COMMIT content + completed operation", "call"),
        ],
    )
    sequence(
        "cancellation",
        "Cancellation and final commit race",
        ["User", "API", "OperationService", "Worker", "SQLite"],
        [
            (0, 1, "cancel(operation_id)", "call"),
            (1, 2, "cancel requested", "call"),
            (2, 4, "BEGIN IMMEDIATE; read current state", "call"),
            (0, 0, "alt queued → cancelled; running → cancelling; terminal → 409", "note"),
            (4, 2, "commit state before returning", "return"),
            (3, 4, "final publication transaction checks state", "call"),
            (
                0,
                0,
                "alt cancellation wins → cancelled without publish; completion wins → cancel rejected",
                "note",
            ),
        ],
    )
    sequence(
        "rebuild",
        "Rebuild: old index readable until atomic replacement",
        ["API", "Queue", "Worker", "Mutation lock", "SQLite"],
        [
            (0, 1, "enqueue rebuild → 202", "call"),
            (2, 1, "FIFO claim", "call"),
            (2, 3, "acquire exclusive mutation lock", "call"),
            (2, 4, "read stored text; close snapshot", "call"),
            (
                0,
                0,
                "preprocess: tokenize every stored document; ordinary searches bypass maintenance queue",
                "note",
            ),
            (2, 4, "BEGIN; cancellation check; replace all postings", "call"),
            (2, 4, "commit rebuilt index + operation completion", "call"),
            (2, 3, "release lock", "call"),
        ],
    )
    sequence(
        "lifecycle",
        "Startup, restart recovery and shutdown",
        ["Uvicorn", "Lifespan", "FileLock", "Worker", "SQLite"],
        [
            (0, 1, "start single-process application", "call"),
            (1, 2, "acquire per-database lock", "call"),
            (1, 3, "create worker task", "call"),
            (3, 4, "running / cancelling → interrupted; queued retained", "call"),
            (0, 0, "loop: FIFO claim → execute → commit result; no automatic retry", "note"),
            (0, 1, "shutdown", "call"),
            (1, 3, "request cooperative stop; await task", "call"),
            (1, 2, "release process lock", "call"),
        ],
    )
    sequence(
        "membership",
        "Collection membership and exclusions",
        ["Interface", "WebResourceService", "SQLite", "SearchService"],
        [
            (0, 1, "add/remove resource membership", "call"),
            (1, 2, "validate collection + hierarchy", "call"),
            (
                0,
                0,
                "alt remove → persistent exclusion; add → clear own exclusion, reject excluded ancestor",
                "note",
            ),
            (1, 2, "commit membership + activity", "call"),
            (3, 2, "recursive included descendants MINUS excluded descendants", "call"),
            (2, 3, "deduplicated scoped document IDs", "return"),
        ],
    )
    sequence(
        "testing",
        "Testing and CI: independent evidence",
        ["GitHub Actions", "pytest", "SQLite / mocks", "Chromium"],
        [
            (0, 1, "locked Linux / macOS / Windows checks", "call"),
            (1, 2, "temporary databases, controlled network", "call"),
            (
                0,
                0,
                "property tests compare indexed results with independent full scan; failure injection verifies rollback",
                "note",
            ),
            (0, 3, "Linux real browser workflow", "call"),
            (3, 2, "localhost API and persistent worker", "call"),
            (1, 0, "test results; Ruff / mypy / strict docs", "return"),
        ],
    )


if __name__ == "__main__":
    main()
