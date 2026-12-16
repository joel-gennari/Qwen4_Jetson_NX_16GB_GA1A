# Round 80 · Can GA1A repair its own browser game?

The [frozen task](task.py) gives the model a goal, game mechanics and six file interfaces. Each target starts as one newline. The operator supplied no maps, functions, styling or completed examples. The worker has one local Qwen4 model for both the first attempt and corrections. It receives a bounded diagnostic and its previous rejected answer. A trusted testing host detects failures. The model does not write the tests or decide whether its own answer passes.

## What the checks cover

- [Level solver](checks.cjs) checks dimensions, boundary walls, inventory and distinct maps. It searches legal player and crate positions for a path to every goal. It does not give those paths to the model.
- Movement tests cover walls, single and chained pushes, completed states, counts and mutation of earlier state. Session tests replay every sector with undo, restart, victory and a return to the first sector.
- The [browser probe](browser.cjs) checks the page structure, keys, buttons, numbered counters, individual tiles and win state. It tests board dimensions on 1280 × 800 and 390 × 844 viewports. It cannot certify visual quality.
- The [host callback](verify.py) checks the file set against the approved contract. It starts an isolated, time-limited Chrome probe through Playwright. The frame has an opaque origin, no network access, a restrictive content policy and no host bridge. The test IDs are data. No model-provided command is run. The static source filters are additional checks and can have false positives. Keep this fixture restricted to this synthetic puzzle.
- The [worker](../../ga1a_worker/README.md#optional-host-verification) tests proposals before writing. The model may retry up to four times, with early stops for repeated changes or failed checks. An unavailable verifier pauses the job. The host must supply the same checks on restart. Final verification rereads the accepted files and runs every contract again.

## First run and verifier correction

The [first run](../../results/2026-12-16/lab-80/first.json) stopped after **eight generations and four accepted files**. The third map had an open border. The next attempt corrected it. The session file also arrived wrapped in Markdown and was corrected on retry. The movement rules and HTML passed immediately.

The controller failed the offline code filter twice. The second candidate contained eight anonymous `function()` callbacks. A case-insensitive pattern misclassified these as a dynamic `Function()` constructor. Rechecking the same rejected controller with the corrected filter passed. This was a verifier fault. The style step never ran.

The only change between the [original hashes](original.sha256) and the [second manifest](live.sha256) was the [case check](verifier-fix.diff). The [negative tests](negative.py) now distinguish the two forms. The second job started with another empty scaffold and a fresh queue. The first job was never resumed. Both runs used the same public task and cannot count as independent benchmarks.

## Second run and stall detection

The [second run](../../results/2026-12-16/lab-80/second.json) accepted five files in 11 calls. The level checker caught the wrong number of crates in sector three. Qwen4 corrected it on the next attempt. Three other retries removed two Markdown fences and a filename header. The HTML passed immediately. The stylesheet failed the desktop board check twice with an identical replacement. The retry ledger recorded the same change digest for both style proposals and the accepted HTML page. The model had returned the entire HTML file as CSS. The worker stopped on that duplicate. It never installed a failed stylesheet or resumed the job.

## Third run with thinking off

We started another empty project to test whether turning thinking off would reduce formatting failures and repetition. The same task, browser checks, 5,120-token ceiling and retry limits applied. The only plan override was `thinking=0`. The [third run](../../results/2026-12-16/lab-80/third.json) passed its first five files without a retry. The controller copied the whole session module, hiding a duplicate definition behind a passing behaviour test. Both stylesheets failed the mobile check. A 390 px board at horizontal position 445 was still centred in a 1,280 px viewport.

Replaying the first stylesheet unchanged reproduced three failures. [Waiting for the actual frame size](resize.diff) gave three passes. The second rejected stylesheet also passed on replay. We kept the blocked result and the same geometry thresholds. The [fourth manifest](fourth.sha256) includes that wait and removes redundant terminal blank lines. The [manifest test](test_trial.py) reconstructs the older checks.

## Follow-up with whole-file detection

The [additional check](strict.py) rejects the full trimmed contents of another approved input of at least 128 characters anywhere in a proposal. It identifies the two filenames and the worker asks for a new candidate. This check belongs to the six-file project. Concatenating sources can be intentional when packaging a game. The [follow-up plan](FOLLOWUP.md) uses thinking off and the corrected viewport timing.

The [fourth job](../../results/2026-12-16/lab-80/fourth.json) started from six empty files and finished in **277.299 seconds**. Levels, rules, session, page and controller passed immediately. The provider rejected the first style reply before browser verification. Its reason was `invalid_reply`, which does not distinguish a cutoff from other invalid responses. Qwen4 returned an accepted stylesheet on the next call. All six checks passed again on the final files. Five steps passed first try and one recovered from a delivery error. No dependency-copy failure occurred in this run. We cannot say that the added diagnostic improved generation.

The [game](../../examples/lunar-freight/README.md) matches all six worker file hashes. A separate [browser test](accept.cjs) found solutions from the rendered tiles and played them through the controls. It cleared all four sectors in 4, 5, 13 and 9 moves on both desktop and touch, verified undo and restart, then wrapped to the first sector. We repeated this on the [offline package](pack.py). A separate [movement oracle](transitions.cjs) checked all four directions at 10,310 reachable player and crate positions across the four levels. Of 41,240 actions, 9,424 were blocked and 1,754 pushed a crate. This covers movement on these maps, excluding arbitrary undo histories, browser versions and every possible screen size.

Six timed generations produced 7,506 tokens in 139.621 generation seconds, **53.76 tokens/s**. The invalid response has no token count or generation time. The elapsed time includes all seven attempts, input processing and verification. This single project is unsuitable for comparing throughput profiles. Across all jobs the guard recorded a peak of 52.062 °C and at least 1,737 MiB available RAM.

## Separate repair tests

We used [fault injection](FAULTS.md) to check repairs that the fourth build never needed. The host presented one defective candidate per fresh disposable queue. The original working file stayed outside the model's inputs. All three errors were rejected before writing. The [results](../../results/2026-12-16/lab-80/faults.json) cover the initial diagnostic and a repeat with [more specific failure details](feedback.diff). Both used thinking off, a 5,120-token limit and a maximum of three repair attempts. All six cases consumed one model call each.

| Injected fault | First test | With position and direction on identity failures |
| --- | --- | --- |
| Count one move as two | Fixed | Fixed |
| Allow pushing two crates | Repeated failure, stopped | Repeated failure, stopped |
| Allow movement after victory | Fixed | Fixed |

The move counter repair matched the control byte for byte. The victory repair differed by a blank line. All four accepted replacements passed the independent movement enumeration and desktop playthrough. The original game already blocked chain pushes. These are three distinct injected faults on a known function. The second run repeats them. There is no observed gain from the extra detail.

The worker can enforce behaviour with a supplied verifier, give the model a chance to correct an error and prevent a failed edit from landing. The first two jobs show real level repairs inside incomplete projects. The completed job recovered from a delivery problem. We have yet to demonstrate a completed game with an unprompted gameplay error repaired in the same run. Keep host verification opt-in and test on fresh projects with independently written checks.

## Recheck locally

Use Python 3, Node, Playwright on the Node search path and Chrome. The live study used the existing boost72 service, one 32K slot, 512 thinking tokens or Off in a 5,120-token response and the same model for each file. No Jetson is needed for the following checks.

```sh
shasum -a 256 -c quality/freight80/frozen.sha256 quality/freight80/followup.sha256 quality/freight80/faults.sha256
python3 -B -m unittest discover -s ga1a_worker
python3 -B -m unittest discover -s quality/freight80
python3 -B -m quality.freight80.negative
node quality/freight80/accept.cjs
node quality/freight80/accept.cjs --packed
```

## Live protocol

Follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) before any replay. [Prepare](bundle.py) a fresh private guard directory outside the source and upload its contents into an empty owner-only directory under the Jetson runtime. Launch its `run` script detached from the runtime root. Confirm the process, guard and exit state. The [guarded relay](gate.py) accepts one connection at a time on the private `model.sock` socket. Forward a spare loopback port to that socket over SSH. The relay connects only to the local model. All candidate verification happens on the Mac.

Run `python3 -B -m quality.freight80.strict NEW_PRIVATE_DIRECTORY PORT --off` for the follow-up or `python3 -B -m quality.freight80.run NEW_PRIVATE_DIRECTORY PORT` for the basic verifier with 512 thinking tokens. Start from the repository root, capturing the counters outside Git. The [runner](run.py) creates six empty files in its own disposable project and submits a job allowing scoped reads and edits. It never accepts a project path to modify. After the job, close the forward and create a `done` marker in the remote guard directory. Inspect the exit code, telemetry, profile and slot before removing the private relay. Never share queues, transcripts, rejected files or guard logs. Preserve the [original plan](PLAN.md) and use unseen tasks for future comparisons.
