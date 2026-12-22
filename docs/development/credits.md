# Sources and credits

Requirement coverage is documented in the traceability matrix. The code uses Python's sqlite3, Unicode normalization, dataclasses, Protocols and asyncio, together with the dependencies declared in pyproject.toml and locked in uv.lock.

BM25 uses the documented standard saturation and length-normalization formula with conventional k1=1.2 and b=.75. The custom index, eligibility, positional matching and ranking are implemented in this project; SQLite FTS is not used.

The browser vendors six SVG icons from Lucide Static 0.468.0; their license is included beside the assets. No icon CDN is required at runtime. Documentation uses Material for MkDocs, mkdocstrings, and MathJax. RouterAI's official documentation and live catalogue support the model configuration; the project does not imply provider endorsement.

Implementation was developed with AI assistance. Review the code and tests and rehearse the demonstration before the instructor examination; automated checks establish behavior, not learner mastery.
