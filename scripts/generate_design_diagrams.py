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

    def atom(x, y, width, height, name, accent, size=15):
        return (
            f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="14" fill="#ffffff" stroke="{accent}" stroke-opacity=".22" stroke-width="1.5"/>'
            f'<rect x="{x + 14}" y="{y + height / 2 - 6}" width="12" height="12" rx="4" fill="{accent}"/>'
            f'<text x="{x + 34}" y="{y + height / 2 + size * 0.35}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="{size}" font-weight="550" fill="#182238">{escape(name)}</text>'
        )

    def folder(x, y, size, title, subtitle, accent, tint):
        return (
            f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="30" fill="{tint}" stroke="{accent}" stroke-width="2.5"/>'
            f'<rect x="{x + 24}" y="{y + 22}" width="44" height="6" rx="3" fill="{accent}"/>'
            f'<text x="{x + 24}" y="{y + 58}" font-size="25" font-weight="750" fill="#15203a">{escape(title)}</text>'
            f'<text x="{x + 24}" y="{y + 80}" font-size="13" font-weight="550" fill="#65738c">{escape(subtitle)}</text>'
        )

    def file_names(prefix, nested=False):
        prefix_path = Path(prefix)
        result = []
        for path in files:
            if path == prefix_path or prefix_path not in path.parents:
                continue
            relative = path.relative_to(prefix_path)
            if (len(relative.parts) == 1) == (not nested):
                result.append(relative.name)
        return sorted(result)

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="2740" height="2360" viewBox="0 0 2740 2360"><title>Repository squares: packages, subfolders and atomic files</title><rect width="100%" height="100%" fill="#f4f7fc"/><text x="70" y="66" font-size="42" font-weight="800" letter-spacing="-1.2" fill="#101b31">Repository map</text><text x="70" y="101" font-size="18" font-weight="500" fill="#65738c">Every folder is a square, every subfolder lives inside it, and every tracked file is one atomic tile.</text><text x="2670" y="82" text-anchor="end" font-size="17" font-weight="650" fill="#65738c">generated from git ls-files</text>'
    ]

    # src/search_engine/ root square and its three top-level modules
    parts.append(
        folder(
            70,
            170,
            1450,
            "src/search_engine/",
            "application source package · 4 layers + 3 root modules",
            "#4f46e5",
            "#eef2ff",
        )
    )
    for index, name in enumerate(file_names("src/search_engine")):
        parts.append(atom(880 + index * 194, 194, 180, 58, name, "#4f46e5", 12))

    # domain/
    x, y = 120, 280
    parts.append(
        folder(
            x,
            y,
            650,
            "domain/",
            f"{len(file_names('src/search_engine/domain'))} atomic files · entities and algorithms",
            "#7c3aed",
            "#f5f0ff",
        )
    )
    for index, name in enumerate(file_names("src/search_engine/domain")):
        parts.append(
            atom(
                x + 22 + (index % 2) * 310,
                y + 98 + (index // 2) * 274,
                296,
                256,
                name,
                "#7c3aed",
                20,
            )
        )

    # application/
    x, y = 795, 280
    parts.append(
        folder(
            x,
            y,
            650,
            "application/",
            f"{len(file_names('src/search_engine/application'))} atomic files · use cases and contracts",
            "#2563eb",
            "#eff6ff",
        )
    )
    for index, name in enumerate(file_names("src/search_engine/application")):
        parts.append(
            atom(
                x + 22 + (index % 2) * 310,
                y + 98 + (index // 2) * 135,
                296,
                122,
                name,
                "#2563eb",
                15,
            )
        )

    # infrastructure/ with migrations/ and prompts/ sub-squares
    x, y = 120, 955
    infra_files = file_names("src/search_engine/infrastructure")
    parts.append(
        folder(
            x,
            y,
            650,
            "infrastructure/",
            f"{len(infra_files)} direct files · 2 nested squares",
            "#0d9488",
            "#eefcf9",
        )
    )
    migrations = file_names("src/search_engine/infrastructure/migrations")
    prompts = file_names("src/search_engine/infrastructure/prompts")
    parts.append(
        folder(
            x + 22,
            y + 92,
            258,
            "migrations/",
            f"{len(migrations)} SQL migrations",
            "#0d9488",
            "#d9fbf4",
        )
    )
    for index, name in enumerate(migrations):
        parts.append(atom(x + 36, y + 156 + index * 88, 230, 76, name, "#0d9488", 12))
    parts.append(
        folder(
            x + 294, y + 92, 258, "prompts/", f"{len(prompts)} prompt file", "#0f766e", "#d9fbf4"
        )
    )
    for name in prompts:
        parts.append(atom(x + 308, y + 172, 230, 142, name, "#0f766e", 12))
    for index, name in enumerate(infra_files):
        parts.append(
            atom(
                x + 22 + (index % 3) * 202,
                y + 372 + (index // 3) * 80,
                192,
                70,
                name,
                "#0d9488",
                11.5,
            )
        )

    # interfaces/ with static/ and static/icons/ nested squares
    x, y = 795, 955
    interface_files = file_names("src/search_engine/interfaces")
    parts.append(
        folder(
            x,
            y,
            650,
            "interfaces/",
            f"{len(interface_files)} direct files · static/ contains icons/",
            "#db2777",
            "#fff1f8",
        )
    )
    for index, name in enumerate(interface_files):
        parts.append(atom(x + 22 + index * 202, y + 92, 192, 66, name, "#db2777", 12))
    sx, sy, ss = x + 90, y + 170, 470
    parts.append(folder(sx, sy, ss, "static/", "browser application assets", "#be185d", "#ffe4f1"))
    for index, name in enumerate(file_names("src/search_engine/interfaces/static")):
        parts.append(atom(sx + 16, sy + 92 + index * 112, 142, 102, name, "#be185d", 11.5))
    ix, iy, isize = sx + 170, sy + 92, 260
    parts.append(folder(ix, iy, isize, "icons/", "Lucide SVG icons", "#9d174d", "#fff0f7"))
    icon_files = file_names("src/search_engine/interfaces/static/icons")
    for index, name in enumerate(icon_files):
        parts.append(
            atom(
                ix + 12 + (index % 2) * 118,
                iy + 28 + 70 + (index // 2) * 36,
                112,
                28,
                name,
                "#9d174d",
                9,
            )
        )

    # tests/ square with three subfolder squares and one large atomic conftest tile
    parts.append(
        folder(
            1550,
            170,
            1000,
            "tests/",
            "15 tracked files · 3 package squares + shared fixtures",
            "#d97706",
            "#fff8eb",
        )
    )
    for name in file_names("tests"):
        parts.append(
            f'<rect x="1560" y="206" width="200" height="30" rx="10" fill="#fff" stroke="#d97706" stroke-opacity=".25"/>'
            f'<rect x="1575" y="218" width="8" height="8" rx="3" fill="#d97706"/>'
            f'<text x="1591" y="226" font-family="ui-monospace,Menlo,monospace" font-size="12" font-weight="650" fill="#182238">{escape(name)}</text>'
        )
    test_groups = [
        ("e2e/", 40, 285, "#d97706", "#fff3d4", "test_api · browser · cli", 1),
        (
            "integration/",
            490,
            285,
            "#ca8a04",
            "#fef9df",
            "core · crawler · formats · operations",
            2,
        ),
        ("unit/", 40, 715, "#b45309", "#fff2e0", "answers · config · identity · text", 2),
    ]
    for title, offset_x, offset_y, accent, tint, subtitle, columns in test_groups:
        tx, ty = 1550 + offset_x, offset_y
        group_dir = f"tests/{title.rstrip('/')}"
        names = file_names(group_dir)
        parts.append(folder(tx, ty, 430, title, f"{len(names)} test files", accent, tint))
        inner_width = 386 if columns == 1 else 187
        tile_height = 98 if columns == 1 else 68
        for index, name in enumerate(names):
            parts.append(
                atom(
                    tx + 22 + (index % columns) * (inner_width + 12),
                    ty + 92 + (index // columns) * (tile_height + 12),
                    inner_width,
                    tile_height,
                    name,
                    accent,
                    10.5 if columns == 2 else 12,
                )
            )
    # conftest.py shown as a large atomic file square rather than a folder
    cx, cy = 1550 + 490, 715
    parts.extend(
        [
            f'<rect x="{cx}" y="{cy}" width="430" height="430" rx="30" fill="#ffffff" stroke="#f59e0b" stroke-width="2.5" stroke-dasharray="10 9"/>',
            f'<rect x="{cx + 131}" y="{cy + 118}" width="168" height="168" rx="42" fill="#fff1cc" stroke="#f59e0b" stroke-width="2"/>',
            f'<rect x="{cx + 196}" y="{cy + 184}" width="38" height="38" rx="12" fill="#f59e0b"/>',
            f'<text x="{cx + 215}" y="{cy + 338}" text-anchor="middle" font-family="ui-monospace,Menlo,monospace" font-size="26" font-weight="700" fill="#182238">conftest.py</text>',
            f'<text x="{cx + 215}" y="{cy + 368}" text-anchor="middle" font-size="14" fill="#65738c">shared pytest fixtures · atomic file</text>',
        ]
    )

    # project root files panel
    parts.extend(
        [
            '<rect x="1550" y="1210" width="1000" height="360" rx="30" fill="#f1f5f9" stroke="#475569" stroke-width="2.5"/>',
            '<rect x="1574" y="1232" width="44" height="6" rx="3" fill="#475569"/>',
            '<text x="1574" y="1268" font-size="25" font-weight="750" fill="#15203a">project root</text>',
            '<text x="1574" y="1290" font-size="13" font-weight="550" fill="#65738c">configuration, lockfile and repository metadata</text>',
        ]
    )
    for index, name in enumerate(root_names):
        parts.append(
            atom(1574 + (index % 4) * 241, 1302 + (index // 4) * 128, 223, 112, name, "#64748b", 13)
        )

    # tooling folders as large squares
    tooling = [
        ("scripts/", "SVG generators, profiler and smoke test", "#2563eb", "#eff6ff", 63),
        ("benchmarks/", "search profiling and measurements", "#0d9488", "#effcf9", 728),
        ("demo/", "sample local text documents", "#db2777", "#fff1f8", 1393),
        (".github/", "continuous integration", "#7c3aed", "#f4f0ff", 2058),
    ]
    for title, subtitle, accent, tint, tx in tooling:
        names = file_names(title.rstrip("/"))
        parts.append(
            folder(tx, 1680, 620, title, f"{len(names)} direct files · {subtitle}", accent, tint)
        )
        if title == ".github/":
            workflow_names = file_names(".github/workflows")
            wx, wy = tx + 70, 1776
            parts.append(
                folder(
                    wx,
                    wy,
                    480,
                    "workflows/",
                    f"{len(workflow_names)} workflow file",
                    accent,
                    "#ece5ff",
                )
            )
            for index, name in enumerate(workflow_names):
                parts.append(atom(wx + 30, wy + 122 + index * 100, 420, 84, name, accent, 18))
        else:
            count = len(names)
            tile_height = min(140, (410 - (count - 1) * 14) // max(count, 1))
            for index, name in enumerate(names):
                parts.append(
                    atom(
                        tx + 30,
                        1788 + index * (tile_height + 14),
                        560,
                        tile_height,
                        name,
                        accent,
                        18,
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
