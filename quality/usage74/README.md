# Round 74 · Find the definition and caller together

**16 December 2026.** On [36 generated Python projects](cases.py), tracing imports found both required lines in **34/36** previews, up from **20/36** with ordinary ranking. All 24 named and alias requests included the expected pair. The plain-language requests showed no gain. Use the [opt-in preview](../../index/README.md#find-a-python-definition-and-caller) on an explicitly selected set of files. Keep ordinary search unchanged.

| Query group | Existing rank | With tracing | Lost pairs | Incorrect explicit links |
| --- | ---: | ---: | ---: | ---: |
| Named symbols | 3/12 | 12/12 | 0 | 0 |
| Aliases or competing declarations | 7/12 | 12/12 | 0 | 0 |
| Plain language | 10/12 | 10/12 | 0 | 0 |

Each group used the same family of short generated modules with 2–6 historical mentions. Some callers had a long comment separating the import from its use. Each label fixed the expected path and line in advance. The [control and candidate](check.py) both rebuild the same in-memory lexical and one-hop index on an approved list, without the optional vocabulary fallback. They both recheck the approved snapshot. The only ranking change is to promote declarations and direct imported calls with their own excerpt anchors. A pair scores when the selected ranges cover both lines, even if neither is explicitly linked. No previously covered declaration was lost.

We alternated order on four files and 10,000 source bytes per selection. The [first screen](results.json) recorded 16.45 ms control and 17.22 ms traced median elapsed time. After tightening import and filename handling, the [same-task replay](confirmed.json) reproduced all scores at 16.99 ms and 18.08 ms. Peak traced Python allocations in that replay were 227,271 and 237,129 bytes. The timings include allocation tracing and local Git calls. Memory excludes native SQLite allocations and child processes.

The [separate tests](../../index/test_usage.py) cover denied and stale reads, links, duplicate names, dynamic calls, shadowing and independent checkouts. An import of a sibling module could initially produce a false link for a qualified call. Requiring the specific module path fixed it. The preview also declines filename ambiguity and suppresses suggestions for case-insensitively identical paths.

These tasks qualify for a separate model trial under the [plan](PLAN.md). The screen measures file and line coverage only. These projects deliberately stress competing mentions. They cannot establish how often real code needs tracing, and a static candidate cannot prove runtime dispatch. Use new tasks to measure answer accuracy. Never send previews or approve reads automatically.

## Repeat locally

From the repository root with Python 3.10+ and SQLite 3.43+ with FTS5, run the following on disposable checkouts.

```sh
shasum -a 256 -c quality/usage74/frozen.sha256
python3 -B -m unittest discover -s index
python3 -B -m quality.usage74.check
```
