# Search profile

Run `uv run --frozen python benchmarks/profile_search.py` to reproduce the cProfile report. The committed run used 10, 100 and 500 synthetic documents, each containing four repetitions of `python testing example N`, with 20 identical searches per size. The observed mean elapsed times were 1.796, 2.476 and 5.378 ms/search on the development Mac with Python 3.14.7. The profile shows search orchestration dominating total time; no optimization claim is made. These small synthetic corpora do not predict larger or mixed data performance.
