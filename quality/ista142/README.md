# Round 142 · Can ISTA teach itself a better solving method?

**Completed 20 December 2026.** ISTA corrected one practice error after
seeing the expected answers. Its instruction tied the original solver
on new cases. No instruction qualified for adoption.

| Objective | First score | With proposed method | Decision |
| --- | --- | --- | --- |
| Trace diagnosis | Invalid format | Two invalid replies | Accuracy unknown |
| Signed ranges | 8/8 | No revision | Perfect control |
| Cache tracking | 8/8 | No revision | Perfect control |
| Caller impact | 7/8 | 8/8 | Both 8/8 on the first unseen batch |
| Patch selection | 8/8, then 8/8 on harder cases | No revision | Both controls perfect |

The five hourly windows allowed up to an hour each. The clients ran
for **28 minutes 22 seconds** in total, including setup. All 32 Ultra
requests ended normally. Of these, 21 requested methods and 11 requested
batch answers. The first window accounted for 20 method requests, including
18 rejected proposals with unchanged input. From window two the runner
fed rejection reasons back and clarified the output format. These
changes came from the experiment harness. Only the caller trial produced a
scorable comparison of a model-written method against its control.

For a future trial, calibrate difficulty on separate disposable examples
before freezing fresh batches. Aim for several errors on each initial
batch so both arms have room to improve. Compare the proposed method
with a plain retry given the same feedback and keep confirmation hidden.

## Protocol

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

## Window 3 · Cache tracking

The resident Ultra control solved **8/8** eviction counts in one 68.10 s
request on 19 December 2026. The run began at 21:41:57 AEDT and ended
after 69.9 s with valid delivery, empty dispatch and exit 0. An independent
check ranked letters by last access and counted misses beyond the first
three. It confirmed all eight counts. Retire these development rows.
There were no revision or confirmation calls and no measurable gain or
loss. Keep the original solver.

A preflight SSH timeout cleared on reconnect before launch. The two
event samples showed 41.218 and 44.25 °C with 1,568 and 1,588 MiB
available. A separate launch check saw 1,493 MiB. Guard rotation
prevents a full-run maximum or minimum.

### Window 4 protocol addition before launch

Two consecutive perfect controls left no mistakes to learn from.
Keep the original caller test and report it separately. Only if its
control gets 8/8 with at least 1,800 s remaining, use one additional
caller batch within the same process and one-hour alarm. The harder
caller updates the state modulo 47 for up to 14 steps and stops at
40 or above. The hypothesis is that a method for tracking each run's
stopping point can help on longer traces.

The [runner](loop.py) freezes seeds 142400–142402 for this extension.
Start with a fresh Ultra control. Use only the matching harder rows
for revisions and both confirmations. Keep the same scoring and
adoption rules. Do not pool scores across difficulties. Drop any
unconfirmed instruction and preserve the original solver. The extension
does not apply to other windows.

## Window 4 · Caller impact

The run at 22:50:31 AEDT on 19 December 2026 used the original caller
task from `64a7ef0`. The control missed row seven. ISTA proposed
resetting each row, checking negative remainders, doubling before adding,
stopping at the threshold and then subtracting. Its first revision fixed
row seven, retaining all seven previous solves. An independent prefix
calculation verified all 16 attempted rows. On the recovered row the old
caller finished at 38 and the new one at 39, a difference of 1.

| Batch | Control | With instruction | Gains | Losses |
| --- | --- | --- | --- | --- |
| Development | 7/8 in 72.29 s | 8/8 in 53.53 s | 1 | 0 |
| First unseen | 8/8 in 47.23 s | 8/8 in 48.76 s | 0 | 0 |

Generating the instruction took 119.91 s. All five calls finished
normally with no format failures or cutoffs. The run took 343.7 s,
exit 0, empty dispatch. The unseen tie failed the gain requirement.
No second confirmation, harder caller trial or adoption. Retire the two
attempted batches. The advice about positive remainders also needs
care because negative multiples of six have a zero remainder.

A preflight SSH timeout cleared before launch. Event samples reached
44.843 °C with a minimum 1,565 MiB available. Monitor rotation prevents
full-run extremes. No speed claim.

### Window 5 protocol addition before launch

Keep the original five-option patch task. Only after an 8/8 initial
control with at least 1,800 s remaining, test a separate harder set
within the same hour. All five options fit the first example, and the
other two distinguish the correct option. Include signed inputs with
Python modulo. The hypothesis is that ISTA can teach itself to check
discriminating examples. Freeze seeds 142500–142502. Report the two
difficulty levels separately, starting the harder set with its own
Ultra control. Use the same strict rules for revisions, both unseen
batches and rollback. Leave the original solver unchanged unless a
safe method qualifies for the scoped opt-in solver.

## Window 5 · Patch selection

The runner from `6eae573` started at 23:47:10 AEDT on 19 December
2026. The original Ultra control scored **8/8** in 38.46 s. The harder
control also scored **8/8** in 115.39 s. All five options matched the
first observation in every harder row. Independent tests checked the
unique choice against the remaining examples. Both deliveries were
valid. There were no revisions, wins, losses or confirmation requests.
Retire both development batches. No instruction to adopt.

The client finished in 155.9 s with exit 0 and empty dispatch. Event
samples reached 43.625 °C with at least 1,437 MiB available. The guard
file rotated before review, so full-run extremes are unknown. The same
resident owner and gateway were healthy and idle at final verification.
