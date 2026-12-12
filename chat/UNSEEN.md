# Fresh natural-language retrieval check · 2026-12-12

**The tested semantic expansion found 3 of 12 target files within the first four results. Ordinary search found 4 of 12.** Expansion lost one third-place hit and added none. Both ranked two targets first. These results favor keeping ordinary search as the default for this budget.

| Checkout | Off, hits | On, hits | Off, median ms | On, median ms |
| --- | ---: | ---: | ---: | ---: |
| A | 0/4 | 0/4 | 112.8 | 176.8 |
| B | 2/4 | 2/4 | 45.1 | 317.9 |
| C | 2/4 | 1/4 | 31.9 | 156.1 |
| Pooled | 4/12 | 3/12 | 45.1 | 179.0 |

An independent reviewer chose four eligible tracked targets per checkout from a sample of file names and declarations. The reviewer wrote one paraphrased request per target without exact filenames or code identifiers and froze those pairs locally before seeing results or reading the semantic implementation and its tuning cases. All 12 targets were indexed. The same 12 queries ran once per mode with `QWEN4_SEMANTIC=0` and `1`, alternating the starting mode. Each call allowed four files and 10,000 source bytes. A hit required the nominated file in the returned selection.

Elapsed time covers the complete local retrieval call over existing indexes, with zero files reparsed. Peak elapsed times were 124.4 ms off and 606.2 ms on. The enabled mode used glossary expansion seven times and local expansion five times. No source or query went to a model server. This small test can miss useful alternative files and says nothing about the quality of the selected lines or generated answers. Future tuning against these observations needs another fresh check.

Tested source SHA-256 prefixes were `4760ce396f10` for semantic expansion and `fb8b61132318` for retrieval. The private frozen question and target manifest had SHA-256 `0f8e49d35ea5990f1d19a4524c783824639962d866a6704bed2fb5744a1dcc33`. Only aggregate results are retained in Git.
