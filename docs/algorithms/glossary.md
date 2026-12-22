# Terms / Термины

| English | Русский | Meaning |
| --- | --- | --- |
| Token occurrence | Вхождение токена | One lexical occurrence with position and original character span |
| Term | Терм | A distinct normalized lexical value; several occurrences may share it |
| Inverted index | Инвертированный индекс | Term-to-document mapping, retaining positions for phrases |
| Forward access | Прямой доступ по документу | Document-first postings key used for replacement and deletion |
| Term frequency (TF) | Частота терма в документе | Number of occurrences of a term in one document |
| Document frequency (DF) | Документная частота | Number of scoped documents containing the term |
| Inverse document frequency (IDF) | Обратная документная частота | Rarity weight calculated from the scoped corpus |
| Read snapshot | Снимок чтения | One committed database version used for scope, statistics, postings and text |
| Unit of Work | Единица работы | Owner of a transaction; mutation data and audit commit or roll back together |
| Effective membership | Эффективное членство | Direct and inherited resources minus excluded subtrees |

Example: in `python python testing`, there are three token occurrences and two distinct terms. Python's nested dictionary `dict[str, dict[int, set[int]]]` is an in-memory postings representation, not JSON and not the persistent storage format. SQLite stores one normalized term and relational occurrence rows.

With two length-three documents, one containing a query term once and the other not containing it, \(N=2\), \(\operatorname{df}=1\), and \(\overline{L}=3\). With \(k_1=1.2\) and \(b=0.75\), the single-term score is \(\ln 2\approx0.6931\). Repeating a query word does not double its score; phrase matching still preserves repetition and order.
