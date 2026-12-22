"""Shared responsive styling for editable source diagrams."""


def themed_svg(svg: str) -> str:
    """Add consistent diagram-card styling without changing diagram content."""
    style = """<style>svg{max-width:100%;height:auto}rect[rx]{filter:drop-shadow(0 3px 5px rgba(23,32,51,.10))}text{font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}path{stroke-linecap:round;stroke-linejoin:round}</style>"""
    position = svg.index(">") + 1
    return svg[:position] + style + svg[position:]
