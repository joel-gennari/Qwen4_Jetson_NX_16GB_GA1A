# Independent headless worker

Use this opt-in worker for a reviewed sequence of bounded edits. The client submits a job to an owner-only queue and can disconnect. A separate process reads the approved files, requests one replacement per step from Qwen4 and checks the results. CLI commands can reconnect from another terminal or over SSH. The browser, editor and Cline can all be closed.

**Use an isolated working copy.** Keep your original project and a recoverable copy of your work. Use existing UTF-8 text files that you own. Stop other writers and turn off file watchers, automatic builds and deployment hooks in that copy. Treat generated text as untrusted even if the specified checks pass. The worker has no shell or project execution tool. Each step can replace one named file. Each journal supports a separate local filesystem directory on the same volume as the files.

## Run a job

Use Python 3.10 or later on macOS or Linux with [atomic file exchange support](../quality/recovery67/README.md). Run the commands at the GA1A source root. Start the raw Qwen4 server separately or provide a loopback SSH forward to it. The worker uses 127.0.0.1 port 8094 by default. Choose a dedicated trusted local queue directory outside any checkout. The default is `~/.local/share/qwen4/worker`. Use the same account and state directory on every invocation.

The following example creates a disposable project and queue beside one another. The project files are data only. Save the temporary directory name so you can reconnect.

```sh
demo=$(mktemp -d)
printf '%s\n' "$demo"
mkdir "$demo/project"
printf 'parked\n' > "$demo/project/state.txt"
printf '{"ready":false}\n' > "$demo/project/report.json"
cat > "$demo/plan.json" <<'JSON'
{
  "goal": "Mark the pickup ready and update the public report.",
  "rules": ["Preserve the JSON key and use a boolean for its value."],
  "baseline": [{"id":"initial", "path":"state.txt", "exact":"parked\n"}],
  "steps": [
    {
      "id": "state",
      "target": "state.txt",
      "reads": [],
      "needs": [],
      "work": "Set the state to the single lowercase word ready.",
      "checks": [{"id":"state_ready", "path":"state.txt", "exact":"ready\n"}]
    },
    {
      "id": "report",
      "target": "report.json",
      "reads": ["state.txt"],
      "needs": ["state"],
      "work": "Set ready to true if state.txt says ready.",
      "checks": [{"id":"report_ready", "path":"report.json", "json":{"ready":true}}]
    }
  ],
  "integration": [
    {"id":"final_state", "path":"state.txt", "exact":"ready\n"},
    {"id":"final_report", "path":"report.json", "json":{"ready":true}}
  ]
}
JSON
python3 -B -m ga1a_worker --state "$demo/queue" submit --workspace "$demo/project" --allow-read < "$demo/plan.json"
```

Copy the returned `id` into `job` and start the consumer independently. On a permanently running host it can continue after the CLI disconnects. No system service is installed. Protect any redirected diagnostics outside the project.

```sh
job=REPLACE_WITH_RETURNED_ID
nohup python3 -B -m ga1a_worker --state "$demo/queue" serve --port 8094 >"$demo/worker.log" 2>&1 </dev/null &
worker_pid=$!
python3 -B -m ga1a_worker --state "$demo/queue" status "$job"
```

By default every proposal waits for review. When the status reaches `waiting_approval`, inspect the diff, file contents and original check list. The diff command prints JSON so terminal control characters in an untrusted change remain escaped. Use the complete digest shown with that exact proposal. Repeat for the next step. Approval covers applying this edit and restoring the previous file if its checks fail. A request to resume cannot grant approval.

```sh
python3 -B -m ga1a_worker --state "$demo/queue" diff "$job"
python3 -B -m ga1a_worker --state "$demo/queue" approve "$job" REPLACE_WITH_REVIEWED_DIGEST
python3 -B -m ga1a_worker --state "$demo/queue" status "$job"
```

For unattended work, **add `--allow-edits` at submission** only after reviewing the entire plan and isolating its files. This authorizes replacement of every listed target and rollback on failed checks for that job. The permission remains in the private queue across restarts. There is no switch to upgrade an existing submitted job. `--allow-read` always authorizes local access to all listed targets and reads, and transmission of task information and selected files to the trusted local model. Neither flag grants permission to execute model replies.

## Controls and recovery

Commands below use the same `python3 -B -m ga1a_worker --state DIR` prefix.

| Command | Behaviour |
| --- | --- |
| `serve` | Single consumer for this queue. Revisit jobs in rounds. Default one-second idle poll, configurable with `--poll` between 0.05 and 60 seconds. |
| `serve --once` | Perform at most one dispatch, including any pending recovery or approval application. |
| `serve --drain` | Stop when a complete sweep makes no progress. Waiting for approval, service unavailability or a busy slot may leave jobs incomplete. Inspect status independently. |
| `status ID` | Return JSON including `status`, completed step IDs in `done`, pre-satisfied step IDs in `satisfied`, reserved `attempts`, returned `usage`, `failed` check IDs, `stops`, delivery `reason` and the pending `digest`. |
| `pause ID` | Suspend a queued or running job. A generation underway is interrupted and its reply discarded. A file transaction already holding the metadata lock finishes first. |
| `resume ID` | Requeue a paused job, preserving the original attempt budgets and pending approvals. |
| `cancel ID` | Stop further work. Discard an unapproved proposal or restore an interrupted approved change that has yet to pass checks, provided the journal and live files agree. Already verified edits remain. |
| `diff ID` | Inspect the latest recorded edit. The digest applies to the active proposal only. |
| `approve ID DIGEST` | Authorize the matching current proposal for the worker to apply. Stale approvals and changed files fail closed. |

A healthy idle model slot is required for generation. The worker defers to an occupied slot and rechecks capacity before generating. A raw foreground request arriving during an active generation may wait. Pause the job before taking over the slot for interactive work. Multiple queues sharing a server are not scheduled together. Use one queue per model and one job per isolated workspace. The lease is local to that queue.

To stop the example consumer after confirming its PID, run `kill "$worker_pid"` in the original shell. Restart `serve` with the same queue after a reboot or interruption. A reserved call whose result was lost still costs an attempt. The next dispatch uses the durable workspace journal to identify edits already made. An outstanding approval still requires the original digest. A pending unverified action can require manual investigation if the workspace has changed. Keep the private job folder intact until all recovery questions are settled.

A `blocked` result means there is no safe next step under the current plan. Review stop reasons, failed checks and incomplete steps. For new evidence or changed scope use a newly reviewed plan on an isolated copy. For `cancel_conflict`, inspect both file versions and the [journal](../quality/recovery67/README.md) before doing anything further. A conflicting cancellation retains the job's claim to the workspace. A previously `complete` job that detects later edits during status inspection becomes blocked. Retire completed projects before reusing their working copies.

## Plan boundaries

- Required fields are `goal`, `rules`, `steps` and `integration`. The optional `baseline` runs once at submission. All check lists supplied must be nonempty. Each check has a unique ID within its list, a path from the approved set and one of `exact`, `contains`, `json`, `schema_id`, `sha256` or `python_syntax: true`. See [checks and limitations](../quality/recovery67/README.md). Use independent expectations. JSON comparison rejects duplicate object keys. Syntax only checks parseability. The checks cannot establish runtime correctness or replace separately approved project tests.
- Each step has a unique short `id`, a `target` unused as a target in any other step, `work`, `needs`, `reads` and `checks`. Dependencies must refer to earlier steps. Include at least one check for the target. A strong whole-file target check (`exact`, `json` or `sha256`) with all checks already passing lets a step complete without a model request. Checks for substrings, syntax and schemas alone do not skip generation.
- List additional files in `reads` or [include the direct dependencies](#group-dependency-reads). The next input contains the original goal and rules, verified dependency IDs, selected current files, step instructions and recent failed check IDs. Keep expected results out of those IDs. The worker sends no transcript, hidden reasoning or grading key. All step and integration checks must pass on the final approved file set.
- Organise a large project as small steps with narrow inputs. A job has at most 1,024 distinct approved files, 1 MiB per file and 16 MiB of selected content in total. Avoid hidden paths, symlinks, hard links, binaries, special permissions and writable-by-others targets. The complete file replacement must fit the output budget. The original terminal newline convention is preserved. Prefixes, prose and Markdown produced by the model count as file contents. Check the actual result.
- Optional top-level `max_tokens` defaults to 3,072 including `thinking` (default 512, zero disables it). The provider measures the rendered request against the live slot. Excessive inputs block the job before a reservation. Narrow the selected files or split the work.
- Optional `max_retries` defaults to two after the first attempt per step. `max_attempts` defaults to 64 per job. Choose a ceiling that can cover the intended work. [Stall detection](../quality/stall66/README.md) suppresses a repeated failed candidate and recognises repeated failed checks. A blocked step allows other dependency-ready work to proceed. `usage` includes available timing and token counters for successfully returned provider replies. Failed, cancelled or interrupted calls can consume reservations without contributing timing data.
- The trusted state directory must be owner-only (0700), outside every checkout and on the workspace volume. Each job stores its private plan, scoped evidence and possibly source text and proposed edits unencrypted. Protect the parent, queue, model host and backups. Keep the queue off network filesystems and never copy it into Git. There is no remote control listener. Anyone with the account's filesystem access can control jobs. The worker assumes a trusted user and a dedicated working copy, without competing writers.

## Group dependency reads

Use `"reads": "dependencies"` in a step to send the current target plus all direct, verified outputs named in `needs` in one request. For example, `"needs": ["level", "rules"]` includes both earlier targets automatically. The worker adds no transitive files and performs no discovery call. Use an explicit list of paths instead if you need only a subset or additional inputs. An empty list keeps the target alone. Review all paths before submission.

For a standalone suggestion before planning, provide a short description and up to 64 candidate names. This opt-in command sends only the supplied description and catalogue to the local model at port 8094. It never opens a project or changes a job.

```sh
printf '%s\n' '{"work":"Implement movement using level collision and player state.","candidates":["level.js","rules.js","keys.js"]}' | python3 -B -m ga1a_worker.reading --allow-metadata
```

The response suggests zero, one or two names. Review them before using them as a step's `reads` list. Invalid IDs and malformed responses fail closed. In [Arcfall](../quality/arena79/README.md), suggestions matched two of four expected pairs.

For raw source replacements, add `"source_only": true` to a step. A leading Markdown fence or standalone target filename on the first nonblank line produces retry feedback before approval or a write. This narrow check can reject a valid first line matching the filename. Leave it off for documents, code samples and files where that line is intentional. Continue to check syntax and behaviour independently.

## Optional host verification

Add `"verify": "totals_v1"` to a step to require an additional check supplied by a trusted Python host. Keep the normal step and integration checks. Pass the callback to `engine.serve(queue, model, verifier=verify)` or `engine.dispatch(queue, key, model, verifier=verify)`. The CLI consumer has no verifier. It pauses these jobs before generation or application.

For example, a step targeting `sum` with `"reads": ["rows"]` can check a total calculated from a file of integer rows.

```python
def verify(contract_id, files):
    if contract_id != "totals_v1" or set(files) != {"sum", "rows"}:
        raise ValueError("Unknown contract or inputs")
    total = sum(map(int, files["rows"].splitlines()))
    if files["sum"].strip() == str(total):
        return []
    return [{"rule": "total", "detail": "Include every row in the sum."}]
```

The callback receives a fresh dictionary of the target and the step's approved reads, with the proposed text substituted for the target. It returns an empty list on success or up to three diagnostics containing exactly `rule` and `detail`. Contract and rule IDs allow 1–64 ASCII letters, digits, underscores or hyphens. Use stable rule IDs and nonblank printable details up to 256 characters. Keep tests, expected values, tool output and secrets out of diagnostics. The private queue stores feedback and the most recent rejected file. A retry sends them to the model as `previous_candidate_diagnostics` and `previous_candidate` alongside the current approved files. The usual attempt and context limits apply.

The worker checks a candidate before proposing it. It also requires a pass before skipping an already satisfied step, rechecks a pending edit on approval or recovery, and checks each contract again on the final files. A final regression blocks completion. A missing callback, exception or invalid result pauses the job with `verifier_unavailable`. Restore the same trusted verifier and use `resume ID`. A dispatched call still counts.

The journal binds the plan and contract IDs to approvals. The host is responsible for keeping the implementation fixed across restarts. Use an explicit allowlist and version the IDs when checks change. Keep callbacks fast, bounded and independent of queue operations because recovery and final checks hold the metadata lock. Treat candidate text as untrusted data. Never run candidate code inside the worker or use a contract ID as a command, path or dynamic import. The [offline puzzle trial](../quality/freight80/README.md) uses an isolated browser probe on the testing host for a fixed synthetic game. The [disposable tests](test_verifier.py) exercise the interface using text files.

### Thinking after a verified failure

The worker normally starts with 512 thinking tokens. If you start with `"thinking": 0` and allow at least 2,048 total tokens per call, a step with `verify` now uses 512 thinking tokens for its next permitted attempt after the host rejects a proposal. Only a functional rejection on the most recent attempt for that step triggers this. Task wording, delivery errors and an unavailable verifier cannot trigger it.

This [improved first repairs from 6/12 to 9/12](../quality/repairs82/README.md) in a small Python study. Thinking shares the total token limit and can take longer. The worker records the choice when you submit the plan. Existing jobs keep their settings. The attempt's `usage` records any increase, including after interruption. Duplicate, repeated failure, review and attempt limits still apply.

Set `"repair_thinking": 0` on a verified step to keep its original budget throughout. To specify a different repair budget, use an integer greater than the plan's `thinking` and below `max_tokens`. Choose only one of `repair_thinking` and `repeat_thinking`.

### One higher thinking budget on a repeated failure

For a step with `verify`, add `"repeat_thinking": 512` to try a higher reasoning budget once after a repeated functional failure. In this example set the plan's `thinking` to 0 and leave `max_tokens` above 512. Choose a strictly larger integer than the normal thinking budget and keep it below the total token limit. The plan must have a step retry and a job attempt left. Choosing this policy disables the automatic increase after the first failure.

Two different file proposals must fail the same set of host verifier rule IDs. A new diagnostic message alone cannot reset a limit. Identical file proposals, repeated delivery errors, other local checks and repeated interruptions retain their stops. The worker uses the previous rejected proposal and diagnostics with the original task and approved files. It increases only the thinking budget. Normal review, verification and cancellation still apply.

The worker reserves the attempt before contacting the model. `status` records `repeat_thinking` in that attempt's usage even if interrupted. A failed escalation stops the step. An interruption uses the reservation, including across a restart. A [controlled repair study](../quality/repeat81/README.md) tests this policy on a single game. Keep it opt-in.

## Optional JSON contracts

Use a plan-owned schema when several outputs could be valid. For example, add this top-level field to a plan that edits `fare.json`.

```json
{
  "schemas": {
    "fare": {
      "type": "object",
      "properties": {"cents": {"type": "integer", "minimum": 0}},
      "required": ["cents"],
      "additionalProperties": false
    }
  }
}
```

Use `{"id":"price_contract","path":"fare.json","schema_id":"fare"}` in the step checks, baseline or integration list. State the requirements in the step instructions too. The model receives no registry or expected values. A structurally valid price can still be wrong. Keep a separate `json` check whenever the exact value is known.

The worker validates the registry on submission and binds it to the job's approval digests. A failing target contract stops the candidate before approval or writing. Private status and the next attempt receive up to three diagnostics such as `{"rule":"price_contract","path":"/cents","keyword":"minimum"}`. The path is a JSON Pointer. Unknown keys report the containing object. Invalid or excessive JSON reports `json` at the root. Retry limits, verification after writing, rollback and final checks still apply.

The built-in subset requires one explicit `type` at every node. Unsupported keywords and all references are rejected. There are no network lookups or extra dependencies.

| Type | Optional keywords |
| --- | --- |
| `object` | `properties`, `required` drawn from those properties, boolean `additionalProperties` (defaults to true) |
| `array` | One `items` schema, `minItems`, `maxItems` |
| `integer`, `number` | `minimum`, `maximum`, `enum` |
| `string` | `minLength`, `maxLength`, `enum` |
| `boolean`, `null` | `enum` |

Allow up to 32 schemas totalling 64 KiB in compact JSON, 12 schema levels, 64 properties per object with printable names up to 64 characters, and 64 distinct values of the declared type per enum. Files allow 32 JSON levels including the root. Duplicate keys, invalid Unicode and nonfinite numbers fail. Numbers allow up to 128 characters and adjusted decimal exponents from −308 to 308. Plans with schemas require decimal literals that round-trip through the queue's JSON float storage. File comparisons use decimal values. Integral values such as `1.0` satisfy `integer` and booleans never do.

## Optional Python name checks

For a `.py` target, add `"ruff_names": true` to that step and start the consumer with a trusted, operator-installed Ruff 0.14.10 binary. Omit the field to keep ordinary jobs dependency-free. The plan and model cannot select a program or its arguments.

```sh
python3 -B -m ga1a_worker --state "$demo/queue" serve --ruff /absolute/path/to/ruff
```

Keep the executable outside the workspace and queue, owned by you or root, with no hard links or write access for others. Ruff receives only the original target and proposed replacement in separate stdin calls. Each runs in an empty temporary directory with isolated settings, Python 3.10 as the target, no cache, fixes or inline suppressions, and a five-second timeout.

Before requesting approval or writing, the worker rejects invalid Python and new undefined names (F821) or unbound locals (F823). It counts existing occurrences by rule, symbol and stripped source line. Moving a line preserves its allowance. Changing that line or adding another occurrence can trigger a finding. If the original fails compilation, the replacement must pass with no findings. A step already satisfying a strong whole-file check has no candidate and skips Ruff.

The private `status` result and the next attempt receive up to three findings with rule, symbol and candidate line and column, or `python_syntax` for a parse failure. The normal retry limits apply. Success clears the diagnostics. Existing approval digests and independent checks still apply. A missing, mismatched or failed tool pauses the job with `ruff_unavailable`. Restore the trusted tool, restart the consumer if needed and use `resume ID`. Calls already dispatched count against the budget.

Ruff can flag valid dynamically created names and miss wrong calculations. Leave it off for dynamic code and retain independent checks for behaviour. The [original probe](../quality/tool_reads/LINT.md) and [worker tests](test_lint.py) use hand-written examples. They do not measure live repair quality.

## Reproduce the local checks

The [process fixture](../quality/worker68/check.py) uses a temporary queue, a loopback provider and separate client processes. It checks restart with pending approval, a second worker refusal, foreground availability, pause during generation, resume and cancellation. No generated code runs. See [saved counts](../results/2026-12-15/lab-68/scripted.json).

```sh
python3 -B -m unittest discover -s ga1a_worker
GA1A_TEST_RUFF=/absolute/path/to/ruff python3 -B -m unittest ga1a_worker.test_lint
python3 -B -m quality.worker68.check | diff - results/2026-12-15/lab-68/scripted.json
```
