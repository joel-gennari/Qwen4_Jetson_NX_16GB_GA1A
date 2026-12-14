# Check the second request

The [live check](check_review.py) tests dispatch on a qualified idle boost server. The hypothesis is that only an explicit review adds a request, including after an earlier turn, and that the Short budget stays local to that review. Test four small Python arithmetic questions with Off, quick review, Short review and Off. Require one, two, two and one generation calls respectively. Require the correct integer each time, an independent single-message review without cache reuse enabled, a reasoning signal for Short and an unchanged history for follow-ups. Separately present one deliberately incorrect integer to the reviewer and record whether it corrects it. The first live check did not correct the planted wrong integer with Thinking off. The follow-up repeats the same test, logging review status to distinguish agreement from interrupted generation, and also uses the Short reviewer on the same error. Count a correction only when the replacement is the correct integer. These are integration checks. See [Round 27](../quality/review27/README.md) for coding performance.

Follow the [live client procedure](../AGENTS.md#run-jetson-experiments-safely) and copy the [guarded launcher](../quality/review27/run) as run and the check as client.py into a new private directory under the runtime root. Include only these source dependencies, retaining their relative paths.

- The chat modules are server.py, lab.py, resident.py, clarification.py, early.py, shared_work.py, specialists.py, idle_checks.py, idle_review.py, review_session.py, review_transport.py, model_review.py, answer_check.py, thinking.py, reported_failure.py and power.py.
- The plain chat import dependencies are project_context/scope.py, index/retrieval.py, index/semantic.py and memory/project_memory.py.

From the runtime root in Bash, set d to that fresh relative directory. Hash all files before launch. No project checkout, notes or credentials are required. Never send real project data.

```sh
sha256sum "$d"/{run,client.py,chat/*.py,index/*.py,memory/*.py,project_context/*.py} tune/monitor.py >"$d/manifest"
nohup bash "$d/run" >"$d/dispatch" 2>&1 </dev/null &
```

Inspect dispatch, rows.jsonl, exit and guard.csv. Check the original server process, profile, loaded libraries, lock release, slot and health on completion. The guard stops only the client. No deployment changes. On failure leave the service untouched and diagnose in a new directory.

## Observed on 13 December 2026

Both [initial check](../results/2026-12-13/lab-27/helper.jsonl) and [follow-up](../results/2026-12-13/lab-27/helper_short.jsonl) returned the four correct first answers and made one, two, two and one generation calls. On the extra example, the quick review failed to correct the deliberately wrong answer twice. The follow-up confirmed it agreed with the wrong value. Short produced the correct replacement on that example. Neither this tiny sample nor agreement guarantees correctness. Peak temperatures were 48.34 and 48.69 °C. Available memory stayed at or above 1,870 and 1,878 MiB respectively. Both client guards exited successfully. The original service retained its process, profile and libraries.

### Last-answer action

Repeat the guarded procedure in a fresh directory with [check_last.py](check_last.py) as client.py. Require one initial call, one single-message Short review on demand with an unchanged answer, and rejection of a duplicate action without a third model call. Keep follow-up history unchanged. This is a dispatch check only.

[Live result](../results/2026-12-13/lab-28-fallback/helper.jsonl) on 13 December 2026. The separate Short review took 3.18 seconds, kept the original answer and rejected a duplicate. There were exactly two calls. The guard exited successfully, with 48.31 °C peak and 2,335 MiB minimum available. Verified unchanged boost and healthy service.
