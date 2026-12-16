# Round 95 · One workstation prompt and a four-row retest

## Chat in a project

The old project client searched even for a greeting, launched SSH for each request and printed only a complete reply. The [workstation launcher](../../ga1a_os/PROJECT.md) now keeps one SSH session for conversation and project work. Test whether skipping file search on ordinary chat preserves fast previews, streaming and review. Keep the previous launcher for rollback. Require successful takeover, intact file approvals and no systematic chat slowdown before using it by default.

On the Mac, run both the chat-only launcher and the combined launcher in a fresh pseudo-terminal inside a disposable website. Use the same boost72 board, r88 router, 32K slot, live fast mode and thinking off. Start each turn in a new session after the prompt appears. Alternate order for each pair and reverse it for the repeat. Send each question in one burst, either submitting immediately or pausing 750 ms. Drain terminal output continuously and measure from Return to the first nonblank answer character after the final GA1A label, then to the next input prompt. Exclude the preview panel, connection and login. Initial harness attempts that blocked terminal output or counted ANSI escapes and panel labels were discarded.

| Prompt | Chat only, immediate | Combined, immediate | Chat only, pause | Combined, pause |
| --- | --- | --- | --- | --- |
| How are you? Answer in exactly five words. | 452/735, 181/415 | 224/439, 462/685 | 20/25, 58/59 | 15/17, 52/55 |
| Testing. Reply with just the word ready. | 180/268, 463/511 | 429/519, 226/272 | 112/113, 26/28 | 41/44, 16/18 |
| Write me a two-line poem about a paper kite. | 475/1580, 224/1307 | 269/1320, 469/1614 | 35/525, 98/782 | 14/787, 49/595 |

Each entry gives two runs in milliseconds, first character / next prompt. All 24 exited normally. All 12 paused turns showed a reply in progress or ready before submission. Immediate first-text medians were 338 vs 349 ms, paused medians 46.5 vs 28.5 ms. Immediate completion times totalled 4.816 vs 4.849 s. Order and cached work affect the results. The greeting missed the five-word instruction in both clients. These are interface timings on repeated prompts, not a change in decoding throughput.

A separate synthetic website linked HTML to a stylesheet and then a theme. The first attempt offered an unnecessary stylesheet. Prioritising the linked files limited the repeat to HTML, two stylesheets and root AGENTS.md. The user expressed a colour preference, GA1A asked which element to change and a follow-up identified the header. Rejection left the tree unchanged. Approval changed only one custom property. Both saves preserved byte-identical backups. Offline Chromium checked the hand-written before and expected fixtures. The actual tree matched the expected tree byte for byte. No generated code ran. [Local regression tests](../../ga1a_os/test_unified.py) cover the approval and wire protocol.

## Four-row delivery screen

Hypothesis: the [isolated four-row build](../speed84/PLAN.md) still improves generation but the earlier exact-response failures may block its use. Keep boost72 unless both engines deliver three correct fresh choices and the control failures are resolved. A pass would require a full matched qualification before promotion. Run the [existing launcher](../speed84/run) on the idle 16 GB Orin NX using MAXN, IQ1_M, Q8 DFlash2 depth four, 32K, batch 1,024, r6, greedy seed 1 and cold prompts. Preserve the reference model, r88 and gateway for restoration. No power settings or installed libraries change.

The [screen](screen.py) uses AB, BA, AB. Each pair includes one known long coding case, one known edit, one [Round 94](../speed94/README.md) caller replay and one fresh caller. The 128-token caller check requires the expected A or B with the original scorer. Keep the old and fresh choices separate. Reproduce the report with

```sh
python3 -B -m jetson.speed95.screen results/2026-12-17/lab-95/comparison
```

| Metric | boost72 | Four rows |
| --- | ---: | ---: |
| Three long requests, generation tokens/s | 51.86 | 52.45 |
| Three long requests including overhead, tokens/s | 47.46 | 47.90 |
| Three edits, generation tokens/s | 58.84 | 58.86 |
| Replayed callers | 1/3 | 1/3 |
| Fresh callers | 1/3 | 1/3 |
| Peak temperature | 46.437 °C | 46.343 °C |
| Minimum available memory | 2,127 MiB | 2,125 MiB |

**Keep boost72.** The [paired counters](../../results/2026-12-17/lab-95/comparison/summary.json) show 1.13% more long generation throughput with the candidate. First text arrived later on all three long tasks. All 12 paired answer hashes, stop reasons and token counts matched. The four failing caller responses per arm stopped normally after 58–84 tokens. Hashes cannot tell us whether their prose contained the right choice. Separate formatting reliability from kernel parity in the next study. The shortened workload is unsuitable for comparison with the six-task stock benchmark.
