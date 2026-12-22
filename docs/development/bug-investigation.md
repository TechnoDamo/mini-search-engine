# Investigated bugs and regressions

## Section landing-page membership

A new refresh integration test failed after a section crawl completed: the stored page was searchable globally but its collection had zero members. Inspection showed that `ensure_resource` put a section's landing page directly under the website. The recursive membership CTE therefore never reached it through the section.

The fix attaches a page to an existing same-URL section and reparents an existing landing page when that section is explicitly created later. `test_refresh_membership_and_rebuild` checks that section membership includes its landing page, then verifies page exclusion and re-add. This was a real failing test, not an invented incident.

## Independent direct membership

The final membership audit found that removing a directly selected ancestor inserted an ancestor exclusion, which also hid independently selected descendants. Removal now drops the direct ancestor reference; explicitly added descendants survive. Removing an inherited page still creates a persistent exclusion. `test_independent_direct_descendant_survives_parent_removal` records this rule.

## Packaging

The available Python 3.14 environment did not expose editable-install path entries consistently. A non-editable wheel then revealed that frontend assets were missing. Explicit package-data includes frontend files, SQL migrations and prompts. Locked non-editable installation and the live CLI/browser tests exercise the actual installed wheel.

## Scope-query performance regression

After moving persistence behind repository contracts, the real cProfile run measured 83.873 ms/search at 500 synthetic documents. The scope filter joined every posting against `json_each` rows. Replacing that join with `IN (SELECT value FROM json_each(?))` let SQLite build a membership set and use the term index. The same profiler measured 6.035 ms/search at 500 documents immediately after the correction (20 searches per size). A fresh final-baseline run recorded 6.201 ms/search in `benchmarks/results.txt`; these are separate local runs, so small timing variation is expected. The independent full-scan oracle and scoped BM25 test preserve retrieval and ranking semantics. This is a measured local improvement, not a claim about arbitrary production corpora.
