# Search algorithms

The tokenizer keeps the original text and code-point offsets. It separates punctuation, normalizes each token with Unicode NFC and casefold, and preserves repeated occurrences. `search_postings` has one row per occurrence, keyed by document and position. A term-first index supports lookup; the primary key supports document replacement.

OR uses a union of posting document IDs. AND uses an intersection. Phrase search intersects the candidates and then checks that query terms occur at consecutive positions, including repeated terms.

For scope \(S\), \(N=|S|\), average document length \(\overline L\), document length \(L_D\), term frequency \(f(t,D)\), and document frequency \(df(t)\):

\[
\mathrm{BM25}(D,Q)=\sum_{t\in\mathrm{distinct}(Q)}
\ln\left(1+\frac{N-df(t)+0.5}{df(t)+0.5}\right)
\frac{f(t,D)(k_1+1)}{f(t,D)+k_1(1-b+b L_D/\overline L)}.
\]

Current defaults are \(k_1=1.2\) and \(b=0.75\). Scores sort descending, then immutable document IDs ascending. Scope statistics include all documents in the scope, even those that do not match the query.

![Indexing and retrieval](../assets/diagrams/index-algorithms.svg)

![Transactions and snippet selection](../assets/diagrams/transactions.svg)
