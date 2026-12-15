# Automatic repository search · 2026-12-12

[Project Chat](../chat/README.md) can select relevant code from a question. Include a distinctive symbol or phrase, such as “Why does calculateFreight ignore delivery zones?” Check the preview before sending. Start with the smaller search budget to reduce prompt processing. Increase it when a dependency is missing. Use the [manual selector](../project_context/README.md) when the automatic choices miss the required lines.

## Find a Python definition and caller

If you know a function name and a set of likely files, [preview its uses](usage.py) locally. List the tracked Python files you approve for this lookup. Use paths relative to the checkout root. Qualify duplicate names with their module.

```sh
python3 -B index/usage.py "$PROJECT" lib.fees.net_fee --allow lib/fees.py lib/invoice.py lib/export.py
python3 -B index/usage.py "$PROJECT" net_fee --allow lib/fees.py lib/invoice.py --task "Check whether the invoice applies the fee once."
```

The preview prints relative paths, excerpt ranges, reasons, SHA-256 digests, inferred links and warnings. It builds an in-memory index, reads only the approved source paths and checks the bytes again before returning. Keep the project still during lookup. Rerun after edits. No source is printed, executed, sent to a model or stored in the ordinary index. The optional task is echoed in a printable [`/read-pair` suggestion](../chat/CLINE.md#read-two-files-together) only for a single clear link. Keep sensitive text out of shell history. Review the paths and task before using the suggestion in a new Cline task. Cline requests **both complete files**, including text outside the preview ranges, under its own approvals.

Use up to 128 eligible tracked UTF-8 Python files, 128 KiB each and 4 MiB combined. Symlinks and hard-linked files are rejected. The default preview selects up to four excerpts in 10,000 bytes. It recognises top-level functions, absolute imports rooted at the checkout, package-relative imports and aliases. It can miss dynamic dispatch, local imports, custom import roots and re-exports. It declines ambiguous definitions and conservatively treats a same-name binding in another scope as possible shadowing. Textual guesses carry a warning. A static link is a review candidate.

On [36 synthetic projects](../quality/usage74/README.md), tracing covered both expected lines in 34 previews versus 20 with the same scoped index alone. Plain-language questions remained at 10/12. Ordinary project search below is unchanged.

## Local data and boundaries

[retrieval.py](retrieval.py) runs on the helper host (Jetson, Linux workstation or Mac) with Python, Git and SQLite 3.43+ with FTS5. It makes no network requests. Each resolved project path gets a separate hash-named database under `~/.local/share/qwen4/index/`. Directory permissions are 0700 and database permissions are 0600. Stored data includes relative paths, file metadata, searchable word postings and symbol links. Even without full source text, these are sensitive. There is no encryption beyond what the host already provides. Keep this cache outside version control. To erase an index, close Project Chat and remove the corresponding local database. It rebuilds on the next lookup.

Each search enumerates tracked working files via [scope.py](../project_context/scope.py), including edits since the last commit. The same extension, hidden, sensitive-name and directory filters apply. The index ignores symlinks, untracked files, invalid UTF-8, binary files, filenames with control characters, empty files and files above 4 MiB. A file can still contain credentials, customer information or unrelated material. The filters are not a privacy guarantee. Review the proposed excerpts. Sending a request from Project Chat transfers the selected context to the user's Jetson.

The index checks inode, byte count, modification and change timestamps on each query. It reparses changed files and removes stale entries in a transaction. There is no filesystem watcher. A concurrent edit can require another query. If the tokenizer or extraction logic changes, bump the cache version and reindex.

## Selection

- Split text into passages of up to 56 lines, ending after approximately 3,200 characters when that comes first. Normalize ASCII identifiers into whole, camel-case and underscore terms. Include words from comments and literals.
- Rank passages with SQLite BM25, weighting filename terms by 5, declaration terms by 4 and body terms by 1. Limit to 32 search terms and 768 lexical passage candidates. Keep one anchor per path and promote exact filenames and their namesake tests.
- Search one hop from the three strongest lexical candidates through likely definitions, calls, imports and includes. Skip names appearing in more than 24 link records. This uses language-agnostic patterns. It can miss dynamic dispatch or confuse similarly named symbols.
- Fit smaller files first. Share remaining bytes among oversized files, preserving an anchor line and fitting adjacent complete lines. Within a selected passage, prefer the line matching the most search terms. When lines tie, favor a likely declaration with the exact identifier spelling supplied in the question. Return a selection compatible with the existing bundle renderer. Budgets exclude prompt framing, history and answers. Byte ranges are approximate token budgets.

Plain CLI searches print metadata and paths only. The first command updates the local index. The second runs synthetic tests in isolated homes. The third measures a name-based diagnostic using local working files and prints only aggregates.

```sh
python3 -B index/retrieval.py "$PROJECT" "calculateFreight" --limit 4 --budget 10000
python3 -B -m unittest discover -s index -v
python3 -B index/measure.py "$PROJECT"
```

### Exact declaration coverage · 2026-12-12

The [synthetic cases](test_anchors.py) each put a symbol mention on line 1 and its declaration on line 48 in the same indexed passage. Three large callers share the focused four-file budget of 10,000 bytes with the implementation. The original selection found all three implementation files but stopped on line 43 in Python and 42 in JavaScript and C++. Breaking ties in favor of a named declaration included line 48 in **3/3** excerpts, both on the first query and after refreshing an unchanged index. Each implementation still fit within 2,500 bytes.

Run `python3 -B -m unittest discover -s index -p test_anchors.py` from the root. The checks also cover camel case, underscores and a caller matching more query terms than the definition. This adjustment keeps file ranking and existing indexes intact. It cannot recover a declaration outside the selected passage or guarantee recognition of a multiline signature. No private project or model was used.

## Measurements on three Mac projects

| Project category | Files | Initial index and search | Warm search | Index bytes |
| --- | ---: | ---: | ---: | ---: |
| Inventory | 2,290 | 6.84 s | 0.148 s | 25,829,376 |
| First game with engine | 644 | 2.63 s | 0.057 s | 8,179,712 |
| Second game | 365 | 1.06 s | 0.039 s | 3,747,840 |

These are one initial and one immediate repeat per project with a 49,152-byte, eight-file ceiling. Queries used inventory, stock and quantity for the first, player, movement and camera for the others. The unchanged repeats reparsed zero files. These measurements precede the exact-name ranking adjustment. The earlier sizing survey counted 639 files in the first game. This later scan found 644. No changes to the three projects were made for these tests.

[Results](results.jsonl) are in the same order as the table. The [measurement script](measure.py) checks how often both an implementation and a test with matching filename terms rank in the first four or eight. The first ranking attempt put 104 of 108 pairs within eight. Boosting names before graph expansion also gave 104. Promoting exact names after graph expansion recovered all 108 within four. The prior filename-only search found 108 within eight. This is a tuning replay that favors conventionally named files.

A second diagnostic used the first 24 alphabetically sorted, lowercased long identifiers per repository with one indexed declaration and at least one other linked file. All 72 expected files and identifier strings appeared within four selected excerpts totaling at most 10,000 bytes per query. The expected file ranked first in 67 of 72. A likely caller appeared in 64 of 72 top-four file lists. Filename search found zero expected files in eight using these lowercase unsplit symbol strings. The graph supplied the reference labels. These figures measure known-name lookup and cannot establish semantic relevance, caller completeness or model correctness. No real source or symbol names appear in the committed records.

## Round seven · Finding related terms in plain English

Ask a question such as “Where does the buyer enter their address?” and inspect the selected files in Project Chat. The [search extension](semantic.py) looks up related names already present in this repository, including related declarations. The editable vocabulary covers common coding, commerce and game terms. When it has no match, the optional [Swift helper](neighbors.swift) uses the Mac's installed English word embeddings. This operates at the level of words. It cannot infer arbitrary behavior or learn from chats.

**Default search keeps the original lexical results and their exact excerpt budgets whenever a match exists.** When there are zero lexical hits, conversational queries automatically try related terms. Single-word, explicit code, path and exact stem searches stay on the original route.

Use `retrieve(root, query, expand=True)` or the CLI option `--expand` for mixed search. Half the slots first go to the highest ranked lexical hits if available. Related matches can fill remaining slots, with the prior ranking filling gaps. The same overall byte budget and filters apply. A new candidate can shorten excerpts even if no files are displaced. Across a separate 12-question check, mixed search found three expected filename concepts versus four for lexical search and lost a rank-three hit. For this reason mixed search is opt-in.

A frequent word can be a poor hint. A replay of the 742-file inventory fixture initially confused “reserve” with “available” in hundreds of repetitive declarations. Filtering high-frequency filename and declaration terms restored the original three selected files in all three fixture questions.

The native helper reads up to six question terms and a maximum of 50,000 alphabetic index terms through local pipes. It uses the installed Swift tools and NaturalLanguage framework. The code makes no network requests, starts no persistent service, stores no questions or vectors on disk, and requires no Python packages. Missing native support or a five-second subprocess timeout leaves lexical search available. Set `QWEN4_SEMANTIC=0` when launching Project Chat to disable both expansion methods. CLI JSON reports `semantic` as `exact`, `glossary`, `local` or `fallback`, and `semantic_added` counts selected files outside the original shortlist.

### Local tuning replay · 2026-12-12

We handpicked [23 questions](semantic_check.py) for concepts known to occur in repository filenames. Each omits its expected filename token. A hit means a selected filename stem contains that token in four results within 10,000 bytes. The metric can miss valid implementations with different names, or reward a related test that lacks the answer. No model answers or software correctness were evaluated.

| Project | Lexical only | First vector experiment | With glossary | Median search time with glossary |
| --- | ---: | ---: | ---: | ---: |
| Inventory | 0/8 | 0/8 | 3/8 | 189 ms |
| First game with engine | 1/8 | 2/8 | 6/8 | 92 ms |
| Second game | 1/7 | 4/7 | 7/7 | 45 ms |
| Total | 2/23 | 6/23 | 16/23 | |

The [first experiment](semantic_initial.jsonl) ran the embedding helper on all 23 queries. The [tuning replay](semantic_results.jsonl) used opt-in mixed search and the manually expanded vocabulary on all 23. These are historical mixed-search results. They do not measure the revised default above. The result includes 14 additional hits, both original hits and seven misses. The vocabulary was informed by these questions. Expect different results on unseen wording. The [direct lookup replay](semantic_regression.jsonl) retained all 108 filename pairs and 72 expected symbol excerpts in the first four.

A [separate synthetic check](vector_check.py) outside the glossary used 16 one-word file stems, each holding only a placeholder. The [native results](vector_results.jsonl) found the expected stem in eight of eight top-four lists, seven first, compared with no lexical hits. Unrelated terms appeared too. Inspect the preview before sending. These miniature examples do not measure retrieval on a large unfamiliar codebase.

Run from the checkout with the three local Git roots supplied as environment variables. The two repository scripts print aggregate counts. The comparison scripts explicitly select mixed search for the expansion arm. The vector fixture prints synthetic names only.

```sh
python3 -B -m unittest discover -s index
python3 -B index/semantic_check.py "$INVENTORY" "$FIRST_GAME" "$SECOND_GAME"
python3 -B index/measure.py "$INVENTORY" "$FIRST_GAME" "$SECOND_GAME"
python3 -B index/vector_check.py
```


## Reuse between Preview and Send

One successful native word lookup can be reused in the running helper. The cache keeps a digest of the query vocabulary and index terms, plus matching terms and scores for a reply up to 256 KiB. Source files, excerpts and final model replies are never served from this cache. Each search still checks changed files and reconstructs excerpts. New chat and Forget clear the one-slot cache. The same words against changed vocabulary require a new native lookup.

In a [synthetic eight-file check](cache_check.py), the first search took 786 ms and the immediate repeat 9 ms with no second Swift invocation. A changed declaration triggered a fresh lookup in 252 ms and an explicit reset took 245 ms. The first search includes process startup. These [single samples](cache_results.jsonl) do not estimate full model latency or an average speedup across repositories.
