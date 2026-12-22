"""Render class, dependency, algorithm and nested repository diagrams as editable SVG."""

import ast
import subprocess
from html import escape
from pathlib import Path

from diagram_style import themed_svg

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/assets/diagrams"


def cards(filename, title, items, edges=()):
    width = 1400
    rows = (len(items) + 2) // 3
    height = 90 + rows * 240
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><title>{escape(title)}</title><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8" fill="#315b9e"/></marker></defs><rect width="100%" height="100%" fill="#f8fafc"/><g font-family="system-ui" fill="#172033"><text x="25" y="35" font-size="22">{escape(title)}</text>'
    ]
    for index, (name, lines) in enumerate(items):
        x = 25 + (index % 3) * 460
        y = 70 + (index // 3) * 240
        parts.append(
            f'<rect x="{x}" y="{y}" width="420" height="195" rx="8" fill="#e1edff" stroke="#8ca1b9"/><text x="{x + 14}" y="{y + 27}" font-size="16" font-weight="600">{escape(name)}</text><line x1="{x}" y1="{y + 40}" x2="{x + 420}" y2="{y + 40}" stroke="#8ca1b9"/>'
        )
        for line, text in enumerate(lines[:7]):
            parts.append(
                f'<text x="{x + 14}" y="{y + 63 + line * 17}" font-size="12">{escape(text)}</text>'
            )
    for source, target, label in edges:
        x1 = 235 + (source % 3) * 460
        y1 = 265 + (source // 3) * 240
        x2 = 235 + (target % 3) * 460
        y2 = 70 + (target // 3) * 240
        parts.append(
            f'<path d="M{x1},{y1} L{x2},{y2}" stroke="#315b9e" fill="none" marker-end="url(#arrow)"/><text x="{(x1 + x2) / 2 + 5}" y="{(y1 + y2) / 2}" font-size="10">{escape(label)}</text>'
        )
    parts.append("</g></svg>")
    (OUT / filename).write_text(themed_svg("\n".join(parts)))


def repository():
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.splitlines()
    files = [Path(file) for file in tracked if "__pycache__" not in file]
    root_names = [
        name
        for name in (
            "README.md",
            "pyproject.toml",
            "uv.lock",
            "config.toml",
            "mkdocs.yml",
            ".env.example",
            ".gitignore",
        )
        if name in tracked
    ]

    def atom(x, y, width, height, name, accent, size=20):
        return (
            f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="16" fill="#ffffff" stroke="{accent}" stroke-opacity=".24" stroke-width="1.8"/>'
            f'<rect x="{x + 15}" y="{y + height / 2 - 6}" width="12" height="12" rx="4" fill="{accent}"/>'
            f'<text x="{x + 36}" y="{y + height / 2 + size * 0.35}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="{size}" font-weight="600" fill="#17213a">{escape(name)}</text>'
        )

    def folder(x, y, size, title, subtitle, accent, tint):
        return (
            f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="34" fill="{tint}" stroke="{accent}" stroke-width="3"/>'
            f'<rect x="{x + 26}" y="{y + 24}" width="52" height="7" rx="4" fill="{accent}"/>'
            f'<text x="{x + 26}" y="{y + 68}" font-size="31" font-weight="800" letter-spacing="-0.7" fill="#101a30">{escape(title)}</text>'
            f'<text x="{x + 26}" y="{y + 94}" font-size="16" font-weight="600" fill="#5d6b85">{escape(subtitle)}</text>'
        )

    def file_names(prefix):
        prefix_path = Path(prefix)
        return sorted(
            path.relative_to(prefix_path).name
            for path in files
            if path != prefix_path
            and prefix_path in path.parents
            and len(path.relative_to(prefix_path).parts) == 1
        )

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="3000" height="2600" viewBox="0 0 3000 2600"><title>Repository map: packages, subfolders and atomic files</title><rect width="100%" height="100%" fill="#f3f6fb"/><text x="64" y="71" font-size="50" font-weight="850" letter-spacing="-1.8" fill="#0f1930">Repository map</text><text x="64" y="111" font-size="21" font-weight="550" fill="#5d6b85">Squares are packages and subfolders. Each rounded tile is one tracked atomic file.</text><text x="2934" y="86" text-anchor="end" font-size="19" font-weight="700" fill="#5d6b85">generated from git ls-files</text>'
    ]

    parts.append(
        folder(
            55,
            155,
            1665,
            "src/search_engine/",
            "application source package · 4 layers + 3 root modules",
            "#4f46e5",
            "#edf0ff",
        )
    )
    for index, name in enumerate(file_names("src/search_engine")):
        parts.append(atom(1010 + index * 215, 178, 202, 64, name, "#4f46e5", 17))

    x, y = 105, 270
    parts.append(
        folder(
            x,
            y,
            750,
            "domain/",
            f"{len(file_names('src/search_engine/domain'))} atomic files · entities and algorithms",
            "#7c3aed",
            "#f5f0ff",
        )
    )
    for index, name in enumerate(file_names("src/search_engine/domain")):
        parts.append(
            atom(
                x + 24 + (index % 2) * 346,
                y + 105 + (index // 2) * 304,
                332,
                290,
                name,
                "#7c3aed",
                25,
            )
        )

    x, y = 880, 270
    parts.append(
        folder(
            x,
            y,
            750,
            "application/",
            f"{len(file_names('src/search_engine/application'))} atomic files · use cases and contracts",
            "#2563eb",
            "#edf4ff",
        )
    )
    for index, name in enumerate(file_names("src/search_engine/application")):
        parts.append(
            atom(
                x + 24 + (index % 2) * 346,
                y + 105 + (index // 2) * 145,
                332,
                132,
                name,
                "#2563eb",
                20,
            )
        )

    x, y = 105, 1045
    infra_files = file_names("src/search_engine/infrastructure")
    parts.append(
        folder(
            x,
            y,
            750,
            "infrastructure/",
            f"{len(infra_files)} direct files · 2 nested squares",
            "#0d9488",
            "#ebfbf7",
        )
    )
    migrations = file_names("src/search_engine/infrastructure/migrations")
    prompts = file_names("src/search_engine/infrastructure/prompts")
    parts.append(
        folder(
            x + 24,
            y + 103,
            320,
            "migrations/",
            f"{len(migrations)} SQL migrations",
            "#0d9488",
            "#d8f9f1",
        )
    )
    for index, name in enumerate(migrations):
        parts.append(atom(x + 40, y + 174 + index * 110, 288, 94, name, "#0d9488", 17))
    parts.append(
        folder(
            x + 370,
            y + 103,
            320,
            "prompts/",
            f"{len(prompts)} prompt file",
            "#0f766e",
            "#d8f9f1",
        )
    )
    for name in prompts:
        parts.append(atom(x + 386, y + 195, 288, 166, name, "#0f766e", 17))
    for index, name in enumerate(infra_files):
        parts.append(
            atom(
                x + 24 + (index % 3) * 232,
                y + 440 + (index // 3) * 86,
                220,
                74,
                name,
                "#0d9488",
                15.5,
            )
        )

    x, y = 880, 1045
    interface_files = file_names("src/search_engine/interfaces")
    parts.append(
        folder(
            x,
            y,
            750,
            "interfaces/",
            f"{len(interface_files)} direct files · static/ contains icons/",
            "#db2777",
            "#fff0f8",
        )
    )
    for index, name in enumerate(interface_files):
        parts.append(atom(x + 24 + index * 178, y + 103, 164, 70, name, "#db2777", 16))
    sx, sy, ss = x + 55, y + 190, 535
    parts.append(folder(sx, sy, ss, "static/", "browser application assets", "#be185d", "#ffe3f0"))
    for index, name in enumerate(file_names("src/search_engine/interfaces/static")):
        parts.append(atom(sx + 18, sy + 102 + index * 116, 156, 104, name, "#be185d", 15))
    ix, iy, isize = sx + 190, sy + 96, 325
    parts.append(folder(ix, iy, isize, "icons/", "Lucide SVG icons", "#9d174d", "#fff0f7"))
    icon_files = file_names("src/search_engine/interfaces/static/icons")
    for index, name in enumerate(icon_files):
        parts.append(
            atom(
                ix + 14 + (index % 2) * 154,
                iy + 96 + (index // 2) * 52,
                140,
                44,
                name,
                "#9d174d",
                13,
            )
        )

    parts.append(
        folder(
            1760,
            155,
            1165,
            "tests/",
            "unit, integration and end-to-end verification",
            "#d97706",
            "#fff7e8",
        )
    )
    for name in file_names("tests"):
        parts.append(
            f'<rect x="1795" y="185" width="238" height="40" rx="12" fill="#fff" stroke="#d97706" stroke-opacity=".28"/>'
            f'<rect x="1812" y="199" width="10" height="10" rx="3" fill="#d97706"/>'
            f'<text x="1832" y="211" font-family="ui-monospace,Menlo,monospace" font-size="16" font-weight="700" fill="#17213a">{escape(name)}</text>'
        )
    test_groups = [
        ("e2e/", 35, 260, "#d97706", "#fff1cf"),
        ("integration/", 625, 260, "#ca8a04", "#fef7d9"),
        ("unit/", 35, 795, "#b45309", "#ffefdb"),
    ]
    for title, offset_x, offset_y, accent, tint in test_groups:
        tx, ty = 1760 + offset_x, offset_y
        names = file_names(f"tests/{title.rstrip('/')}")
        parts.append(folder(tx, ty, 505, title, f"{len(names)} test files", accent, tint))
        for index, name in enumerate(names):
            parts.append(atom(tx + 22, ty + 108 + index * 64, 460, 54, name, accent, 17))
    cx, cy = 1760 + 625, 795
    parts.extend(
        [
            f'<rect x="{cx}" y="{cy}" width="505" height="505" rx="34" fill="#ffffff" stroke="#f59e0b" stroke-width="3" stroke-dasharray="12 10"/>',
            f'<rect x="{cx + 144}" y="{cy + 128}" width="216" height="216" rx="52" fill="#fff0c7" stroke="#f59e0b" stroke-width="2.5"/>',
            f'<rect x="{cx + 227}" y="{cy + 211}" width="50" height="50" rx="15" fill="#f59e0b"/>',
            f'<text x="{cx + 252}" y="{cy + 412}" text-anchor="middle" font-family="ui-monospace,Menlo,monospace" font-size="32" font-weight="800" fill="#17213a">conftest.py</text>',
            f'<text x="{cx + 252}" y="{cy + 447}" text-anchor="middle" font-size="17" font-weight="600" fill="#5d6b85">shared pytest fixtures · atomic file</text>',
        ]
    )

    parts.extend(
        [
            '<rect x="1760" y="1355" width="1165" height="380" rx="34" fill="#eef2f7" stroke="#475569" stroke-width="3"/>',
            '<rect x="1786" y="1379" width="52" height="7" rx="4" fill="#475569"/>',
            '<text x="1786" y="1423" font-size="31" font-weight="800" fill="#101a30">project root</text>',
            '<text x="1786" y="1449" font-size="16" font-weight="600" fill="#5d6b85">configuration, lockfile and repository metadata</text>',
        ]
    )
    for index, name in enumerate(root_names):
        parts.append(
            atom(
                1786 + (index % 4) * 280,
                1474 + (index // 4) * 132,
                258,
                114,
                name,
                "#64748b",
                18,
            )
        )

    tooling = [
        ("scripts/", "SVG generators, profiler and smoke test", "#2563eb", "#edf4ff", 55),
        ("benchmarks/", "search profiling and measurements", "#0d9488", "#ebfbf7", 775),
        ("demo/", "sample local text documents", "#db2777", "#fff0f8", 1495),
        (".github/", "continuous integration", "#7c3aed", "#f5f0ff", 2215),
    ]
    for title, subtitle, accent, tint, tx in tooling:
        names = file_names(title.rstrip("/"))
        parts.append(
            folder(tx, 1840, 700, title, f"{len(names)} direct files · {subtitle}", accent, tint)
        )
        if title == ".github/":
            workflow_names = file_names(".github/workflows")
            wx, wy = tx + 80, 1950
            parts.append(
                folder(
                    wx,
                    wy,
                    540,
                    "workflows/",
                    f"{len(workflow_names)} workflow file",
                    accent,
                    "#ece7ff",
                )
            )
            for index, name in enumerate(workflow_names):
                parts.append(atom(wx + 30, wy + 120 + index * 120, 480, 100, name, accent, 23))
        else:
            count = len(names)
            tile_height = min(150, (520 - (count - 1) * 12) // max(count, 1))
            for index, name in enumerate(names):
                parts.append(
                    atom(
                        tx + 30,
                        1950 + index * (tile_height + 12),
                        640,
                        tile_height,
                        name,
                        accent,
                        20,
                    )
                )
    parts.append("</svg>")
    (OUT / "repository.svg").write_text(themed_svg("\n".join(parts)))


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
            f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="16" fill="{palette[title]}" stroke="#8ca1b9"/><text x="{x + 20}" y="{y + 32}" font-size="20" font-weight="600">{escape(title)}</text>'
        )
        for index, line in enumerate(lines):
            parts.append(
                f'<text x="{x + 20}" y="{y + 60 + index * 22}" font-size="14">{escape(line)}</text>'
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
    repository()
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


if __name__ == "__main__":
    main()
