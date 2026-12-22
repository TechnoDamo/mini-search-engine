"""Generate editable SVG schema cards from the actual migration DDL."""

import html
import sqlite3
from pathlib import Path

from diagram_style import themed_svg


def main():
    root = Path(__file__).resolve().parents[1]
    connection = sqlite3.connect(":memory:")
    connection.executescript(
        (root / "src/search_engine/infrastructure/migrations/001_initial.sql").read_text()
    )
    tables = [
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    colors = {
        "collections": "#e1edff",
        "collection": "#e1edff",
        "content": "#e0f3e9",
        "web": "#fff0d4",
        "search": "#eee5ff",
        "history": "#ffe4ea",
        "system": "#e6edf2",
    }
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="2300" viewBox="0 0 1400 2300"><title>SQLite tables and foreign keys</title><rect width="1400" height="2300" fill="#f8fafc"/><g font-family="monospace" font-size="12" fill="#172033">'
    ]
    for index, table in enumerate(tables):
        x = 20 + (index % 4) * 345
        y = 35 + (index // 4) * 450
        columns = connection.execute(f'PRAGMA table_info("{table}")').fetchall()
        foreign = connection.execute(f'PRAGMA foreign_key_list("{table}")').fetchall()
        color = colors.get(table.split("_")[0], "#e1edff")
        svg.append(
            f'<rect x="{x}" y="{y}" width="330" height="420" rx="10" fill="{color}" stroke="#9aa7b8"/>'
        )
        svg.append(
            f'<text x="{x + 12}" y="{y + 25}" font-weight="bold">{html.escape(table)}</text>'
        )
        for line, column in enumerate(columns):
            label = f"{column[1]}: {column[2]}" + (" PK" if column[5] else "")
            svg.append(f'<text x="{x + 12}" y="{y + 50 + line * 17}">{html.escape(label)}</text>')
        for line, key in enumerate(foreign):
            label = f"{key[3]} → {key[2]}.{key[4]}"
            svg.append(
                f'<text x="{x + 12}" y="{y + 290 + line * 17}" font-size="10">{html.escape(label)}</text>'
            )
    svg.append("</g></svg>")
    (root / "docs/assets/diagrams/schema.svg").write_text(themed_svg("\n".join(svg)))


if __name__ == "__main__":
    main()
