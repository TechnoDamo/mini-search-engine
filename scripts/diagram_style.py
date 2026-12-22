"""Shared responsive light/dark styling for editable source diagrams."""


def themed_svg(svg: str) -> str:
    """Add print-friendly scaling and dark palette without changing diagram content."""
    style = """<style>svg{max-width:100%;height:auto}@media(prefers-color-scheme:dark){text{fill:#e5eaf2}rect[fill="#f8fafc"]{fill:#111820}rect[fill="#e1edff"]{fill:#1b3557}rect[fill="#e0f3e9"]{fill:#173c32}rect[fill="#fff0d4"]{fill:#44361d}rect[fill="#eee5ff"]{fill:#34264e}rect[fill="#ffe4ea"]{fill:#452736}rect[fill="#e6edf2"]{fill:#253440}}</style>"""
    position = svg.index(">") + 1
    return svg[:position] + style + svg[position:]
