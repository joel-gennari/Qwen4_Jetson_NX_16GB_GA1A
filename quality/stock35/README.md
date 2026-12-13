# Stock Qwen4 and GA1A on the same 16 GB Jetson

**Equal information and Short thinking gave 7/12 on each engine.** GA1A generated **2.63×** as many tokens per generation second and finished **60% sooner**. It was faster in all three blocks. Both engines gained and lost solves relative to one another. The [predeclared](PLAN.md) speed criterion passed. No configuration met the quality criterion against stock on all original requests because each lost at least one solve.

| All choices supplied before generation | Stock solved | GA1A solved | Stock time | GA1A time | Stock tok/s | GA1A tok/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Block 1 | 2/4 | 2/4 | 138.23 s | 58.42 s | 15.73 | 39.45 |
| Block 2 | 3/4 | 2/4 | 134.92 s | 52.40 s | 15.77 | 42.97 |
| Block 3 | 2/4 | 3/4 | 127.24 s | 49.53 s | 15.78 | 42.38 |
| **Total** | **7/12** | **7/12** | **400.39 s** | **160.35 s** | **15.76** | **41.50** |

GA1A gained the loop trace and queue tasks and lost the missing intervals and scheduling tasks. The stock queue answer used a bound special method outside the grader’s allowed set. That is a grader rejection, not evidence its algorithm was wrong.

### With three decisions left open

| Original questions | Solved | Clear | Conflicts | Time | Generation tok/s | Correct/hour |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock Short | 6/12 | 6/9 | 0/3 | 436.55 s | 15.78 | 49 |
| Boost Short | 5/12 | 5/9 | 0/3 | 178.22 s | 40.10 | 101 |
| Boost + Check task | 6/12 | 4/9 | 2/3 | 261.54 s | 38.59 | 82 |
| Above + Short review | 9/12 | 7/9 | 2/3 | 440.69 s | 38.10 | 73 |

- The 12 checks took 108.54 s. Qwen asked about tie-breaking and queue order. Both typed replies reversed the proposal. Waiting and cancellation took 6.12 s combined. The 11 answers took 146.88 s and each reused just 13 input tokens. The planner missed the call pricing conflict and returned an invalid format for the counter, blocking a previously correct answer. It asked no unnecessary questions.
- The 11 reviews took 179.15 s. They corrected the alias trace, scheduling and slicing, preserving all six checked solves. Relative to stock, this workflow gained five solves but lost missing intervals and the counter. Leave review optional. This is a selected small sample with one attempt each.
- [All 64 completed calls](../../results/2026-12-13/lab-35/run.json) showed thinking and normal stops. No cutoffs. The four guarded sessions reached at most 51.312 °C with at least 2,022 MiB available. The original boost profile, library hashes, health, idle slot, experiment port closure and free lock were verified afterward.

## What the comparison measures

We used the same **Qwen4-35B-A3B IQ1_M** model and mapped IQ4_NL table on a single Orin NX 16 GB in MAXN. The [stock build](../../results/2026-12-13/lab-35/stock.sha256) uses unmodified [pinned llama.cpp](../../snapshots/2026-12-12-boost/upstream), the original physical batch of 128 and no draft model or GA1A overrides. We matched the 32K context on both sides. The earliest installation used 4K. These measurements apply to this quantization and board.

[GA1A boost](../../jetson/profile.boost) uses a physical batch of 1,024, the production CUDA libraries, routing, compact sampler, shortlist, prompt template, lookup and Q8 DFlash2 with four draft tokens. Each engine used one slot, greedy sampling, seed 1, presence penalty 1.5 and **Short thinking** with 512 reasoning tokens within 3,072 total. We checked the reasoning signal without saving reasoning. Optional model experiments and adaptive batching were off. No editor, tools, previous turns, project context or test feedback.

The [12 new prompts](tasks.py) include six Python functions, three traces and three data or logic tasks. Each four-task block has one explicit rule conflict. Engines ran in GA1A/stock, stock/GA1A, GA1A/stock order with the same tasks per pair. Each task contributes once to each score. These are different blocks, so there are no repeat estimates of variance for an individual prompt.

- **Matched engines** use the same nine clear questions and the same three questions with decisions supplied before generation. Each answer starts cold. This is the primary comparison for speed and correctness.
- **Original questions** leave the decisions open. We score against the preselected rules even if the model had to guess. Only Check task gets a simulated reply when it asks. This measures the workflow including user information. A correct guess does not establish that the model detected a conflict.
- **Check task** uses the current proposal planner with 256 thinking tokens within 768, followed by a cache-enabled Short answer on the original input with any clarification appended. The displayed summary stays out. For every question we simulate a typed answer after three seconds. A usable proposal starts a private answer, cancelled on typed input. [Confirming a proposal](../overlap34/README.md) can be faster. A malformed check blocks the answer.
- **Short review** adds a separate cold Check answer on every available reply with 512 thinking tokens within 2,560. Score that review even if the original was better. In chat you see both and can choose.

Wall time sums the streamed requests, including prompt reading, any checks, scripted waits and cancellation. It excludes model loading, browser transport, UI work, local grading and human review. The [client](client.py) reproduces the model requests on Jetson loopback. Generation speed divides total predicted tokens, including thinking, by summed generation seconds. Incomplete draft streams affect wall time only. Correct answers per hour in the [summary](../../results/2026-12-13/lab-35/summary.json) include automated grading of the delivered answer. With such short tasks these are illustrative rates.

## Grading and replay

The [frozen plan](PLAN.md) and [hashes](../../results/2026-12-13/lab-35/frozen.sha256) predate scoring. Review synthetic answers privately before running any code. Use the [restricted Mac worker](../README.md) for eligible functions. A single failed case, mutation, unsupported construct, bad format or cutoff loses the task. Inspect the non-enumeration requirement on gaps manually. For the other six answers require exact JSON arrays with correct types and no prose. The [oracles](cases.py) stay off the Jetson.

```sh
out=results/2026-12-13/lab-35
shasum -a 256 -c "$out/frozen.sha256"
python3 -B -m quality.stock35.report | diff - "$out/summary.json"
python3 -B -m unittest discover -s quality/stock35
```

The public report validates pairing, grades and recorded request metadata. It cannot regrade private responses. Use fresh tasks for independent testing. To reproduce privately, follow the [board procedure](../../ROUND7.md). Check idle boost, the weight hashes and compiled libraries first. Place [run](run), [session](session), client.py, tasks.py, chat/{clarification,early,answer_check}.py and the upstream, weights.sha256 and stock.sha256 manifests in one fresh private subdirectory of the runtime. Create a manifest with runtime-relative SHA-256 entries for those files plus serve, qwen4, boost.sha256 and tune/monitor.py. Launch the run script detached from the runtime root with closed stdin and a private dispatch log. It takes the lock, checks idle chat, runs the guarded sessions on loopback 18094 and restores boost. Verify exit codes, loaded files, profile, lock release and health. Inspect the private answer files on the Mac. Only after review, run `python3 -B -m quality.stock35.report --reviewed PRIVATE_DIRECTORY` to produce the sanitized record. Keep original responses and logs outside Git.

### Why an answer can fail despite correct numbers

The Python grader accepts a bare function or a single Python fence. The primary results include all submission failures. As a secondary diagnostic after inspection we also extracted lone Python fences from replies with extra prose. In the integer-only cap task we replaced exception statements with a failing sentinel in the diagnostic copy, since the restricted worker rejects even unreachable raises. A reached sentinel fails the case. Neither change earns primary credit. With the rule supplied, both cap implementations passed 263/263 in this diagnostic. With the decision missing, both had wrong charges.

The gaps request explicitly forbids enumerating missing days. A solution can pass all 3,907 examples yet still scan the entire date range. We manually checked both distinct functions and recorded the decisions by answer hash in [report.py](report.py). Review new functions before adding any new hashes.
