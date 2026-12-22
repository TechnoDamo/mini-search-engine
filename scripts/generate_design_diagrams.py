"""Render class, dependency, algorithm and nested repository diagrams as editable SVG."""

import ast
import html
from pathlib import Path

from diagram_style import themed_svg

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/assets/diagrams"


def cards(filename, title, items, edges=()):
    width = 1400
    rows = (len(items) + 2) // 3
    height = 90 + rows * 240
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><title>{html.escape(title)}</title><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8" fill="#315b9e"/></marker></defs><rect width="100%" height="100%" fill="#f8fafc"/><g font-family="system-ui" fill="#172033"><text x="25" y="35" font-size="22">{html.escape(title)}</text>'
    ]
    for index, (name, lines) in enumerate(items):
        x = 25 + (index % 3) * 460
        y = 70 + (index // 3) * 240
        parts.append(
            f'<rect x="{x}" y="{y}" width="420" height="195" rx="8" fill="#e1edff" stroke="#8ca1b9"/><text x="{x + 14}" y="{y + 27}" font-size="16" font-weight="600">{html.escape(name)}</text><line x1="{x}" y1="{y + 40}" x2="{x + 420}" y2="{y + 40}" stroke="#8ca1b9"/>'
        )
        for line, text in enumerate(lines[:7]):
            parts.append(
                f'<text x="{x + 14}" y="{y + 63 + line * 17}" font-size="12">{html.escape(text)}</text>'
            )
    for source, target, label in edges:
        x1 = 235 + (source % 3) * 460
        y1 = 265 + (source // 3) * 240
        x2 = 235 + (target % 3) * 460
        y2 = 70 + (target // 3) * 240
        parts.append(
            f'<path d="M{x1},{y1} L{x2},{y2}" stroke="#315b9e" fill="none" marker-end="url(#arrow)"/><text x="{(x1 + x2) / 2 + 5}" y="{(y1 + y2) / 2}" font-size="10">{html.escape(label)}</text>'
        )
    parts.append("</g></svg>")
    (OUT / filename).write_text(themed_svg("\n".join(parts)))


def main():
    model = ast.parse((ROOT / "src/search_engine/domain/models.py").read_text())
    classes = []
    for node in model.body:
        if isinstance(node, ast.ClassDef):
            fields = [
                "+ " + child.target.id + ": " + ast.unparse(child.annotation)
                for child in node.body
                if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name)
            ]
            methods = [
                "+ " + child.name + "()"
                for child in node.body
                if isinstance(child, ast.FunctionDef)
            ]
            parents = ", ".join(ast.unparse(base) for base in node.bases)
            classes.append((node.name + (" : " + parents if parents else ""), fields + methods))
    cards("classes.svg", "Domain classes: actual declarations and inheritance", classes)
    cards(
        "dependencies.svg",
        "Manual dependency injection and persistence boundaries",
        [
            (
                "Interfaces",
                [
                    "Typer CLI → localhost HTTP",
                    "Vanilla browser → same REST API",
                    "Pydantic input/output contracts",
                ],
            ),
            (
                "bootstrap.py",
                [
                    "Constructs one Services graph",
                    "Constructor injection of adapters",
                    "One mutation lock and FIFO worker",
                ],
            ),
            (
                "Application services",
                [
                    "Documents / collections / search / index",
                    "Web resources / operation / activity",
                    "AnswerGenerationService",
                ],
            ),
            (
                "Core-owned Protocols",
                [
                    "DocumentStore / CollectionStore",
                    "SearchStore / IndexStore",
                    "WebResourceStore / OperationStore",
                    "ActivityStore / LLMProvider",
                ],
            ),
            (
                "Infrastructure adapters",
                [
                    "sqlite3 stores and Unit of Work",
                    "HTTPX pinned public-IP acquisition",
                    "OpenAI-compatible RouterAI adapter",
                ],
            ),
            (
                "Domain",
                [
                    "Identity dataclasses and immutable values",
                    "Unicode tokenization / positions",
                    "Boolean eligibility / phrase matching",
                    "BM25 / original-text snippets",
                ],
            ),
        ],
        [(1, 3, "injects"), (2, 5, "uses"), (0, 3, "through application")],
    )
    cards(
        "index-algorithms.svg",
        "Lexical indexing and retrieval",
        [
            (
                "1. Original Unicode text",
                [
                    "Preserve unnormalized text",
                    "😀 Café Python → original offsets",
                    "Span end is exclusive",
                ],
            ),
            (
                "2. Lexical occurrences",
                [
                    "Letters / numbers / combining marks",
                    "NFC + casefold each original token",
                    "Retain stop words, repeats and positions",
                ],
            ),
            (
                "3. Positional relation",
                [
                    "term_id / document_id / position",
                    "start_offset / end_offset",
                    "One logical index for every scope",
                ],
            ),
            (
                "4. B-tree access paths",
                [
                    "(document_id, position) primary key",
                    "(term_id, document_id, position) index",
                    "Read speed trades write cost and space",
                ],
            ),
            (
                "5. Eligibility",
                [
                    "OR: union of document IDs",
                    "AND: intersection of distinct terms",
                    "PHRASE: consecutive positions",
                    "Repeated phrase tokens remain ordered",
                ],
            ),
            (
                "6. Scoped ranking and viewer",
                [
                    "All eligible docs define N and average",
                    "Distinct query terms scored by BM25",
                    "Score descending then immutable ID",
                    "Page results → original-text highlights",
                ],
            ),
        ],
    )
    cards(
        "transactions.svg",
        "Consistency, snippets and failure boundaries",
        [
            (
                "WAL readers",
                [
                    "BEGIN one read snapshot",
                    "Scope + statistics + postings + text",
                    "Release before AI and activity writes",
                ],
            ),
            (
                "Document replacement",
                [
                    "Tokenize outside transaction",
                    "BEGIN IMMEDIATE → replace text/postings",
                    "Mutation audit in same transaction",
                    "Exception rolls back all changes",
                ],
            ),
            (
                "Website publication",
                [
                    "Download / parse outside transaction",
                    "Group sources by hostname",
                    "One atomic commit per website",
                    "Earlier websites survive later failure",
                ],
            ),
            (
                "Cancellation",
                [
                    "Status and content checked in one write",
                    "Cancelling first → no final publication",
                    "Completion first → reject cancellation",
                ],
            ),
            (
                "Snippet selection",
                [
                    "Prefer complete phrase",
                    "Then distinct terms / occurrence count",
                    "Then earliest original-text window",
                    "Return spans, never generated HTML",
                ],
            ),
            (
                "Lexical RAG",
                [
                    "Full ranking → bounded top-K excerpts",
                    "Untrusted document text in provider input",
                    "Validate citations against supplied IDs",
                    "Failure preserves ordinary search",
                ],
            ),
        ],
    )
    paths = []
    for base in ["src", "tests", "scripts", "demo", "benchmarks", ".github"]:
        for file in sorted((ROOT / base).rglob("*")):
            if file.is_file() and "__pycache__" not in file.parts and file.suffix != ".pyc":
                paths.append(file.relative_to(ROOT))
    lines = []
    seen = set()
    for path in paths:
        for level in range(1, len(path.parts) + 1):
            prefix = path.parts[:level]
            if prefix not in seen:
                seen.add(prefix)
                lines.append((level - 1, prefix[-1] + ("/" if level < len(path.parts) else "")))
    height = 70 + len(lines) * 18
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="{height}" viewBox="0 0 1100 {height}"><title>Nested repository tree</title><rect width="100%" height="100%" fill="#f8fafc"/><g font-family="monospace" font-size="12" fill="#172033"><text x="20" y="30" font-size="20">Repository: packages, subfolders and leaf filenames</text>'
    ]
    for index, (depth, name) in enumerate(lines):
        parts.append(
            f'<text x="{20 + depth * 28}" y="{65 + index * 18}">{html.escape(name)}</text>'
        )
    parts.append("</g></svg>")
    (OUT / "repository.svg").write_text(themed_svg("\n".join(parts)))


if __name__ == "__main__":
    main()
