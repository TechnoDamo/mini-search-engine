# Web acquisition and maintenance

The application starts one persistent FIFO worker under a file lock for the database. Startup changes running/cancelling operations to interrupted, leaves queued work queued, and starts claiming the oldest queued row. Shutdown requests cooperative stop and waits for the worker before releasing the lock.

Crawling happens outside SQLite write transactions. HTTPS URLs preserve path case, slash and query identity. Each request resolves DNS, rejects non-public addresses, and connects to a selected validated IP with the original hostname used for HTTP Host and TLS SNI. Redirect targets are revalidated and must remain in source scope. Response bytes, depth, page count, redirects and download concurrency are finite. Robots permission is established before acquisition; an unavailable policy fails the source conservatively.

Successful page extraction publishes text, postings and URL aliases transactionally. 404/410 removes searchable documents while retaining resources. Temporary page failures preserve existing content. Collection membership is recursive inclusion minus recursive exclusions; no inherited membership is materialized.

Cancellation and final publication check operation status inside a write transaction. Cancellation that obtains the transaction first prevents publication. Completion that obtains it first changes status to completed and later cancellation is rejected. Queued cancellation prevents the job from being claimed.

Live search refreshes selected sources grouped by website, then searches the committed index and optionally generates an answer. Bulk refresh preserves already committed earlier websites on later failure.
