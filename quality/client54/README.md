# Round 54 · Local coding clients on the same Jetson

[Procedure](PLAN.md) · [Compatibility](../clients53/README.md) · [Measurements](../../results/2026-12-15/lab-54/summary.json) · [Cline setup](../../chat/CLINE.md)

**Keep Cline as the editing client.** The [restricted Claude Code launcher](../../chat/CLAUDE_CODE.md) is useful for questions about one approved file. Its initial request used about one quarter of Cline’s context here. Both clients used local Qwen4. This comparison measures file reads, answer delivery and restart, with no Opus inference, code edits or execution.

## Matched raw requests

Three [synthetic projects](tasks.py) per client. Both clients requested the correct file on all three. Exact means the client returned the requested value after trimming whitespace. A complete pair requires two exact answers and just one authorised read.

| Client and task | Initial input tokens | First result | First seconds | Resume result | Resume seconds |
| --- | ---: | --- | ---: | --- | ---: |
| Claude Code · configuration | 2,755 | Pass | 47.10 | Memory guard | 12.70 |
| Claude Code · dispatch | 2,760 | Extra explanation | 42.68 | Pass | 18.34 |
| Claude Code · mapping | 2,756 | Pass | 48.83 | Pass | 18.73 |
| Cline · configuration | 11,070 | Incomplete XML | 105.46 | Blocked | — |
| Cline · dispatch | 11,127 | Incomplete XML | 107.22 | Blocked | — |
| Cline · mapping | 11,088 | Plain text | 106.13 | Blocked | — |

Claude Code delivered 2/3 exact first answers and 2/3 exact follow-ups, with one complete pair. Each dispatch answer contained the right value. Cline’s strict broker blocked all three final answers despite correct values, so it had **zero delivered pairs and zero attempted follow-ups**. Two stopped after a closed progress checklist with the outer completion tag missing. A [separate handwritten reproduction](mock.py) showed that Cline CLI 2.14.0 accepted that shape and resumed successfully. The strict broker measures a narrower contract than the CLI. No failed response was repaired, executed or regraded.

The median first prompts were 2,756 and 11,088 tokens. The native client spent fewer tokens on instructions in these restricted configurations. Recorded output totalled 167 and 233 tokens respectively across unequal numbers of completed calls. No recorded generation hit the output limit. The broker blocked eight unsolicited tool-free requests per Claude Code case. Client timings include token counting, SSH, integrity checks, buffering, local tool handling and rejection delays. They do not measure raw engine throughput.

## Controls and limits

The installed CLIs used temporary macOS sandbox profiles, a synthetic working directory and a local broker. No other tool or provider was permitted. The [broker](compare.py) checks responses before streaming validated content to the client. Cline used text XML via Chat Completions and Claude Code used native Messages. The clients supply different system text, templates and tool descriptions. Use greedy Qwen4 on 32K boost, thinking off, 3,072 output tokens, one read then one answer, followed by a restart without a read. The older development marker is separate. Treat all these fixtures as used.

The guard stopped the Claude configuration follow-up at 1,199 MiB available and 42.875 °C. It stopped the lab client and preserved the running service. After that pair we waited for more than 1,800 MiB before new tasks and required 1,550 MiB before individual requests. Keep the one-second 1,200 MiB and 75 °C guard throughout. The other five raw cases completed their checks without a guard stop. Timing and completion rates on three cases cannot establish a general winner.

## GA1A integration

On the same development marker, Cline through the editor passed the read and first exact answer. The first request used a 256-token task check and Off for the reply. The next used Off without a repeated check. The client reopened the task and supplied prior contents. The 1,550 MiB preflight blocked immediate resume before inference. The benchmark counts are for the client envelope. The editor adds its own settings. The guarded fixture starts a fresh editor per request and does not exercise pending decisions or background review.

**Returning after idle succeeded.** In a separate supervised run, the CLI read the file and returned the correct marker. After a 653.28 s pause including the Jetson readiness check, we restarted Cline with the original task ID. It answered the second question exactly without reading again. The first turn took 86.01 s and the resumed turn 69.73 s including test overhead. Minimum available memory was 1,504 MiB and peak temperature 46.312 °C. This used the CLI’s private task storage. A separate [scripted check](../../chat/CLINE.md#what-has-been-tested) verified the named save and restore across fresh credentials. The pause was a lab condition, not a required delay in the launcher.

The [API checks](../../results/2026-12-15/lab-53/summary.json) counted 140 input tokens and left 29,556 after a 3,072-token reserve. A separate 33,022-token request was 3,326 tokens over budget. A large Cline task received HTTP 413 before any generation. An explicit standalone fraction calculation returned 95/8 using Full and the bounded calculator. These are integration checks only.

## Does a Cline reminder help?

On four **reused** post-read inputs the default GA1A Short request delivered **4/4** exact, complete XML answers. Adding a reminder to close both tags also delivered **4/4**. Keep the current instructions. The reminder added 39 input tokens per request and recovered no failures. All eight generations confirmed thinking and stopped normally. Peak temperature 46.625 °C and minimum available memory 1,792 MiB. Each second request could reuse its predecessor’s prefix. Avoid a speed comparison.

This [replay](delivery.py) starts from the development read result and the three file results from the raw comparison. It measures only the next model answer, with no CLI restart or new file selection. The GA1A request uses 512 reasoning tokens within 3,072, a presence penalty of 1.5 and the editor’s normal settings. The raw trial used thinking off and separate client settings. Only the reminder changed within the replay. The 4/4 does not isolate the effect of thinking or establish a gain on new projects.

## Reproduce safely

Run [local tests](../../AGENTS.md#test-locally-first) and `python3 -B -m quality.client54.mock` on a Mac with the pinned CLIs. The mock tests valid XML and a deliberately incomplete example. The live tools below use the [Jetson procedure](../../AGENTS.md#run-jetson-experiments-safely). Start each command separately after checking health, boost, loaded libraries, an idle 32K slot, free space and memory. Stop on a failed guard and inspect its telemetry before any new work. Use a fresh owner-only directory outside all checkouts. Keep both machines’ working data private.

```sh
umask 077
work=$(mktemp -d)
python3 -B -m quality.client54.preflight "$work/raw53"
python3 -B -m quality.client54.launch "$work/api54" api
python3 -B -m quality.client54.launch "$work/launcher54" launcher
python3 -B -m quality.client54.compare "$work/claude_probe" claude probe
python3 -B -m quality.client54.compare "$work/cline_probe2" cline probe
```

Repeat the comparison command for each client (`claude`, `cline`) and task (`configuration`, `dispatch`, `mapping`). Use `"$work/paired54/CLIENT-TASK"` for each destination. Alternate the leading client. The assisted development probe uses `ga1a probe`. Add `--idle-resume` only for the separate return after normal service idling. A delivery replay needs the synthetic post-read requests from this private run. For each case use `python3 -B -m quality.client54.delivery "$work" "$work/delivery54/CASE" CASE`. Never supply real project data. Restore normal access and verify service health at the end.
