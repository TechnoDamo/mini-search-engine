# Search profile

Run `uv run --no-editable python benchmarks/profile_search.py` after a fresh locked install. The current committed cProfile result uses 10, 100 and 500 synthetic documents, each containing four repetitions of `python testing example N`, with 20 identical searches per size. Mean elapsed times were 2.012, 3.490 and 6.201 ms/search on the development Mac with Python 3.14.7.

The repository-boundary refactor initially introduced a nested JSON-table join; the 500-document run rose to 83.873 ms/search. The measured correction uses an indexed set-membership subquery and is described in the bug investigation. These small synthetic corpora do not predict larger or mixed data performance; no query cache is involved.
