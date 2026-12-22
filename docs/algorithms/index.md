# Search and ranking

The tokenizer keeps the original text and Unicode code-point offsets. It separates punctuation, normalizes each token with Unicode NFC and case folding, and preserves repeated occurrences. `search_postings` has one row per occurrence, keyed by document and position. A term-first index supports lookup; the primary key supports document replacement.

## Boolean and phrase retrieval

OR uses a union of posting document IDs. AND uses an intersection of the eligible documents for each distinct term. Phrase search intersects the candidates and then checks that query terms occur at consecutive positions, including repeated terms. These operations determine eligibility before ranking.

## Scope-specific BM25

For a query \(Q\), let \(Q^*\) be its distinct terms. Ranking uses only documents eligible under the selected Boolean or phrase mode. For document \(D\) in scope \(S\):

| Symbol | Meaning |
| --- | --- |
| \(N=\lvert S\rvert\) | Number of documents in the selected scope |
| \(f(t,D)\) | Occurrences of term \(t\) in document \(D\) |
| \(\operatorname{df}(t)\) | Number of scoped documents containing term \(t\) |
| \(L_D\) | Number of token occurrences in document \(D\) |
| \(\overline{L}\) | Mean document length across the entire scope |
| \(k_1\) | Term-frequency saturation parameter |
| \(b\) | Document-length normalization parameter |

The score is

\[
\operatorname{BM25}(D,Q)=
\sum_{t\in Q^*}\operatorname{IDF}(t)\,
\frac{f(t,D)(k_1+1)}
{f(t,D)+k_1\left(1-b+b\dfrac{L_D}{\overline{L}}\right)},
\]

where

\[
\operatorname{IDF}(t)=
\ln\left(1+\frac{N-\operatorname{df}(t)+0.5}
{\operatorname{df}(t)+0.5}\right).
\]

The current defaults are \(k_1=1.2\) and \(b=0.75\). Repeating a query term does not multiply its score because summation is over \(Q^*\). Scope statistics include every document in the scope, including documents excluded by the query. Results sort by score descending, then immutable document ID ascending.

### Worked example

Consider two documents of length three. A single-term query occurs once in one document and not at all in the other, so \(N=2\), \(\operatorname{df}(t)=1\), \(f(t,D)=1\), and \(L_D=\overline{L}=3\). Therefore

\[
\operatorname{IDF}(t)=\ln\left(1+\frac{2-1+0.5}{1+0.5}\right)=\ln 2.
\]

For the matching document, the saturation and length factor is

\[
\frac{1(1.2+1)}{1+1.2\left(1-0.75+0.75\cdot\dfrac{3}{3}\right)}=1.
\]

Thus its score is \(\ln 2\approx0.693147\); the other document has score zero because \(f(t,D)=0\).

![Indexing and retrieval](../assets/diagrams/index-algorithms.svg)

![Transactions and snippet selection](../assets/diagrams/transactions.svg)

See the [search glossary](glossary.md) for concise English and Russian definitions.
