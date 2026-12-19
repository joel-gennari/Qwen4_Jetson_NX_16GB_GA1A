# Round 142 · Can ISTA teach itself a better solving method?

Five separate one-hour windows use the resident [ISTA 32K gateway](../../ga1a_os/ISTA_RESIDENT.md).
The hypothesis is that ISTA can use scored mistakes to write a reusable
instruction that improves its own first answers on fresh inputs. The control
is the guided gateway without the additional method. Both solver arms and
all revisions use Ultra (8,192 thinking tokens, 9,216 total maximum, greedy,
seed 1, no prompt caching). Actual thinking can finish earlier. No weight
updates, model switches, tools or execution of model output.

| Window | Objective | Measure |
| --- | --- | --- |
| 1 | Find the first wrong state in a modular arithmetic trace | First mismatch index or zero |
| 2 | Count qualifying values in signed Python ranges | Exact count |
| 3 | Simulate a three-entry LRU cache | Eviction count |
| 4 | Trace a changed helper through an early-exit caller | Signed difference in final values |
| 5 | Select a patch consistent with observed behaviour | Unique matching option |

[The runner](loop.py) fixes three independent seeded batches per goal.
Each batch is **one request with eight rows**, so rows need not be statistically
independent. A strict JSON integer array is required. Count invalid deliveries
and cutoffs separately. Development feedback includes the correct answers,
the incumbent method and recent attempts. Only plain text can enter the next
solver prompt. Reject a development change unless it adds correct rows and
retains all previous ones. Stop on a perfect development score, 20 revisions,
insufficient time, a busy service or the one-hour alarm. A ceiling on the
control leaves no demonstrated gain. An invalid control permits diagnostics only.

Freeze the best method before confirmation. Compare control first on fresh
batch one and method first on fresh batch two. Require at least one gain
and zero losses **on each batch**, stopping on failure. Never feed these
scores back into tuning. An incomplete comparison is inconclusive. Reserve
all attempted cases from future independent studies. Report call times as
cost, not a speed comparison. The alarm bounds the client. Check for an
in-flight server request after a timeout.

Review a qualifying method for correctness, specificity, safety and answer
leakage. Adopt a safe winner in a separate opt-in solver for that exact task
with tests before advancing. Preserve the frozen comparison and original
request. Omit the method to roll back. Do not generalise to ordinary chat.

## Hourly review

Follow the repository device checks. Use `ga1a doctor` and the resident
status command. Confirm healthy idle ownership, unchanged libraries, the
active guard and no other jobs. Read the current private run with
`ssh jetson 'cd ~/qwen4/runs/ista142-1 && ls && cat events dispatch exit'`
(substitute the window number). Missing exit can mean still running.
Inspect the private guard's rolling monitor.csv under the resident runtime
directory. Record only the observed interval. Never commit raw logs.
Record wins, losses, elapsed time, decision and next step here, in the
journal and roadmap. Verify the local tests and audit before committing.

Launch once per window from the checkout with `sh quality/ista142/start 1`
(substitute the next number). The launcher creates a fresh private directory,
checks the staged script digest and starts a detached client. Check events,
dispatch, process and gateway health. Never start another window while one
is active. Stop after reviewing window five. If a check fails, investigate
before continuing. Keep the installed service and all settings intact.

Run `python3 -B -m unittest discover -s quality/ista142` offline.

## Window 1 · Trace diagnosis

On 19 December 2026 the [original runner](loop.py) at commit `30936f0`
finished in 1,019.5 seconds with exit 0 and empty dispatch. All 23 calls
ended normally. The control (110.30 s) and both candidate solves (145.24
and 88.18 s) failed strict delivery. The original events distinguish
neither the exact formatting defect nor the underlying accuracy. No
confirmation calls, measurable wins or losses, or adopted instruction.

Of 20 revision requests, two produced testable methods. Requests 3–20
were rejected by the method filter and used identical prompts because
rejection left the history unchanged. The specific rejection reasons
were not recorded. Retire the development batch. The hourly guard file
had reset at 20:15 before review. Early live samples reached 44.5 °C
and went as low as 1,607 MiB available. Full-run extremes are unknown.

### Protocol from window 2

Keep the frozen tasks, strict scores, Ultra and adoption rule. Append the
same explicit bare-array requirement to both solver arms. Record delivery
categories and lengths without saving raw replies. Include the attempt
number and recent rejection reasons in revision requests so a failed
filter changes the next prompt. Record guard point samples at events
to retain partial coverage across hourly truncation. Do not pool these
windows with the original trial as a matched comparison.

## Window 2 · Signed ranges

At 20:45:11 AEDT on 19 December 2026, the runner from `3360b18`
started one Ultra control request. The answer passed strict delivery
and matched **8/8** counts in 111.49 seconds. An independent check
stepped through the signed ranges and counted residues 3 and 4 modulo
five. All eight reference counts agreed. The perfect development score
ended the run in 113.3 seconds with exit 0 and empty dispatch.

No revision or confirmation requests ran. There is no measured gain or
loss and no method to adopt. Retire the development rows. The different
tasks prevent attributing valid delivery to the new format reminder.
The two distinct event samples recorded 41.0 and 44.843 °C with 1,531
and 1,607 MiB available respectively. The guard file rotated before
review so full-run extremes are unknown. Continue with LRU eviction
counts under the same protocol.
