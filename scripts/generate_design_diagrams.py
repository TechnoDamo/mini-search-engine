"""Render class, dependency, algorithm and nested repository diagrams as editable SVG."""

import ast
import html
import subprocess
from pathlib import Path

from html import escape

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


def architecture():
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="810" viewBox="0 0 1400 810"><title>Layered application architecture</title><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8" fill="#315b9e"/></marker></defs><rect width="100%" height="100%" fill="#f8fafc"/><g font-family="system-ui" fill="#172033"><text x="40" y="45" font-size="26" font-weight="600">Modular monolith and dependency direction</text>'
    ]
    boxes = [
        (
            100,
            90,
            270,
            100,
            "Browser",
            ["Vanilla HTML / CSS / JavaScript", "Shared document viewer"],
        ),
        (1030, 90, 270, 100, "Typer CLI", ["HTTP client", "Same public REST API"]),
        (565, 230, 270, 100, "FastAPI", ["Pydantic contracts", "Composition root"]),
        (
            565,
            370,
            270,
            100,
            "Application services",
            ["Search / documents / collections", "Operations / answers"],
        ),
        (
            70,
            540,
            320,
            130,
            "Domain algorithms",
            [
                "Unicode positional tokens",
                "Boolean and phrase retrieval",
                "BM25 and original-text spans",
            ],
        ),
        (
            540,
            540,
            320,
            130,
            "Core-owned Protocols",
            ["Stores and Unit of Work", "Fetcher and LLMProvider", "No infrastructure imports"],
        ),
        (
            1010,
            540,
            320,
            130,
            "Infrastructure adapters",
            ["SQLite repositories / crawler", "HTTPX / RouterAI", "Persistent FIFO worker"],
        ),
    ]
    palette = {
        "Browser": "#eee5ff",
        "Typer CLI": "#eee5ff",
        "FastAPI": "#e1edff",
        "Application services": "#e0f3e9",
        "Domain algorithms": "#fff0d4",
        "Core-owned Protocols": "#eee5ff",
        "Infrastructure adapters": "#ffe4ea",
    }
    for x, y, width, height, title, lines in boxes:
        parts.append(
            f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="16" fill="{palette[title]}" stroke="#8ca1b9"/><text x="{x + 20}" y="{y + 32}" font-size="20" font-weight="600">{html.escape(title)}</text>'
        )
        for index, line in enumerate(lines):
            parts.append(
                f'<text x="{x + 20}" y="{y + 60 + index * 22}" font-size="14">{html.escape(line)}</text>'
            )
    arrows = [
        "M235,190 L610,230",
        "M1165,190 L790,230",
        "M700,330 L700,365",
        "M630,470 L290,535",
        "M700,470 L700,535",
        "M1080,670 L900,670",
    ]
    for path in arrows:
        parts.append(
            f'<path d="{path}" fill="none" stroke="#315b9e" stroke-width="2.5" marker-end="url(#arrow)"/>'
        )
    parts.extend(
        [
            '<text x="420" y="515" font-size="14">uses</text><text x="715" y="510" font-size="14">depends on contracts</text><text x="930" y="650" font-size="14">implements</text>',
            '<path d="M1170,670 L1170,705" fill="none" stroke="#315b9e" stroke-width="2.5" marker-end="url(#arrow)"/>',
            '<rect x="950" y="710" width="440" height="42" rx="8" fill="#e0f3e9" stroke="#8ca1b9"/><text x="970" y="737" font-size="15">SQLite WAL: text, postings, membership and activity</text>',
            '<text x="40" y="790" font-size="12">Interfaces → application → domain; adapters implement application-owned contracts.</text>',
        ]
    )
    parts.append("</g></svg>")
    (OUT / "architecture.svg").write_text(themed_svg("\n".join(parts)))


def main():
    architecture()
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
    bases = ["src", "tests", "scripts", "demo", "benchmarks", ".github"]
    tracked = subprocess.run(
        ["git", "ls-files", "--", *bases],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    files = [Path(file) for file in tracked if "__pycache__" not in file]
    root_files = subprocess.run(
        [
            "git",
            "ls-files",
            "--",
            *[
                p
                for p in (
                    "pyproject.toml",
                    "uv.lock",
                    "config.toml",
                    "mkdocs.yml",
                    "README.md",
                    ".env.example",
                    ".gitignore",
                )
                if (ROOT / p).exists()
            ],
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()

    def tree(paths, root):
        nodes = []
        seen = set()
        for path in paths:
            relative = path.relative_to(root) if root else path
            for level in range(1, len(relative.parts) + 1):
                prefix = relative.parts[:level]
                if prefix not in seen:
                    seen.add(prefix)
                    nodes.append(
                        (level - 1, prefix[-1] + ("/" if level < len(relative.parts) else ""))
                    )
        return nodes

    def card(x, y, width, height, title, subtitle, paths, root, accent, tint):
        nodes = tree(paths, root)
        parts = [
            f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="18" fill="#ffffff" stroke="#d8e2ef"/><rect x="{x}" y="{y}" width="8" height="{height}" rx="4" fill="{accent}"/><text x="{x + 30}" y="{y + 38}" font-size="20" font-weight="650" fill="#172033">{escape(title)}</text><text x="{x + 30}" y="{y + 62}" font-size="13" fill="#607089">{escape(subtitle)}</text><line x1="{x + 24}" y1="{y + 80}" x2="{x + width - 24}" y2="{y + 80}" stroke="#e6edf5"/>'
        ]
        for index, (depth, name) in enumerate(nodes):
            is_folder = name.endswith("/")
            line_y = y + 110 + index * 25
            dot_x = x + 32 + depth * 22
            parts.append(
                f'<rect x="{dot_x}" y="{line_y - 12}" width="{10 if is_folder else 8}" height="{14 if is_folder else 10}" rx="3" fill="{accent if is_folder else tint}"/><text x="{dot_x + 20}" y="{line_y}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="14" font-weight="{"600" if is_folder else "400"}" fill="{"#172033" if is_folder else "#42536b"}">{escape(name)}</text>'
            )
        return "\n".join(parts)

    src = [p for p in files if str(p).startswith("src/search_engine/")]
    core = [
        p for p in src if "/domain/" in str(p) or "/application/" in str(p) or len(p.parts) == 3
    ]
    infra = [p for p in src if "/infrastructure/" in str(p)]
    interfaces = [p for p in src if "/interfaces/" in str(p)]
    tests = [p for p in files if str(p).startswith("tests/")]
    tooling = [
        p for p in files if str(p).split("/")[0] in {"scripts", "benchmarks", "demo", ".github"}
    ] + [Path(p) for p in root_files]
    row1 = max(
        len(tree(group, root))
        for group, root in [
            (core, Path("src/search_engine")),
            (infra, Path("src/search_engine")),
            (interfaces, Path("src/search_engine")),
        ]
    )
    row2 = max(len(tree(tests, Path("tests"))), len(tree(tooling, None)))
    first_height = 135 + row1 * 25
    second_height = 135 + row2 * 25
    height = 130 + first_height + 28 + second_height + 45
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1650" height="{height}" viewBox="0 0 1650 {height}"><title>Repository layers, packages and files</title><rect width="100%" height="100%" fill="#f6f9fd"/><text x="50" y="50" font-size="30" font-weight="700" fill="#101c30">Repository structure</text><text x="50" y="78" font-size="15" fill="#607089">Tracked packages, subfolders and source files · generated from git ls-files</text>'
    ]
    parts.extend(
        [
            card(
                50,
                110,
                490,
                first_height,
                "src/search_engine/",
                "domain · application · composition",
                core,
                Path("src/search_engine"),
                "#4f6bed",
                "#a8b7ff",
            ),
            card(
                570,
                110,
                490,
                first_height,
                "infrastructure/",
                "SQLite · HTTPX crawler · LLM adapter",
                infra,
                Path("src/search_engine"),
                "#0f9b8e",
                "#83dcd3",
            ),
            card(
                1090,
                110,
                510,
                first_height,
                "interfaces/",
                "FastAPI · Typer CLI · browser assets",
                interfaces,
                Path("src/search_engine"),
                "#9b5de5",
                "#d4b3fa",
            ),
            card(
                50,
                110 + first_height + 28,
                850,
                second_height,
                "tests/",
                "unit · integration · end-to-end workflows",
                tests,
                Path("tests"),
                "#e8871e",
                "#f6c58f",
            ),
            card(
                930,
                110 + first_height + 28,
                670,
                second_height,
                "project root & tooling",
                "scripts · benchmarks · demo · CI · configuration",
                tooling,
                None,
                "#e0527d",
                "#f3aac0",
            ),
        ]
    )
    parts.append("</svg>")
    (OUT / "repository.svg").write_text(themed_svg("\n".join(parts)))


if __name__ == "__main__":
    main()
