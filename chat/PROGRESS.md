# Private task checkpoints

Use [chat.progress](progress.py) between supervised steps on one local Git checkout. It can recover the last complete checkpoint after a client restart. It never runs actions, edits the project, grants approvals or contacts a model. For the conversation itself use [Cline saves](CLINE.md#save-and-resume-cline-tasks). Project-wide decisions belong in [approved notes](../memory/README.md).

## Save

From the GA1A source root, set `PROJECT` to the absolute root of a trusted Git checkout with at least one commit. Close any pending tool requests and clarification questions. Pause edits while saving or checking the task. The [minimal example](../README.md#save-and-resume-progress) needs no source files. This longer example assumes an approved, tracked UTF-8 file `labels.py` containing `release = "LOT-stone-63"`.

```sh
python3 -B -m chat.progress save parcel --project "$PROJECT" <<'JSON'
{
  "goal": "Check the parcel format.",
  "rules": ["Keep the LOT- prefix."],
  "verified": "Checked the parser.",
  "blockers": "Missing integration test.",
  "next_step": "Check the caller.",
  "pending": false,
  "dependencies": ["Check parser before caller"],
  "completed": ["Inspect parser"],
  "sources": [{"path":"labels.py", "symbol":"release"}],
  "failures": [{"approach":"Empty value", "failure":"Invalid prefix",
                "retry_if":"Prefix becomes optional"}],
  "actions": [{"step":"Inspect parser", "status":"done",
               "check":"Format matches", "recovery":"Initial checkpoint"}]
}
JSON
```

The first six fields are required. Use the original goal and confirmed rules verbatim, `[]` for no rules and `"None"` for no blockers. The other arrays are optional. Each action has a status of `planned`, `started`, `blocked`, `failed` or `done`. Record the checks you performed and how to recover. Treat an interrupted action as unresolved until you inspect the project. Source symbols are labels you supply. The helper hashes the whole referenced file without interpreting code.

For real work, pipe reviewed JSON directly from your client. Keep the task name neutral. Use up to 64 letters, digits, hyphens and underscores, starting with a letter or digit. Exclude credentials, logs, source bodies, transcripts, rejected drafts and hidden reasoning. The command rejects unknown fields and some common credential markers. It cannot recognise every secret in free text.

## Restart or update

```sh
python3 -B -m chat.progress resume parcel --project "$PROJECT"
python3 -B -m chat.progress show parcel --project "$PROJECT"
```

- `resume` checks the checkout and returns the saved task, revision and generation. Verify any incomplete work before continuing.
- `show` retrieves the record for inspection even when the files have changed. Its `checked` field is false. It includes the previous Git ref, workspace digest, source hashes and private filename. Keep the output private.
- To update generation 1, supply a **complete reviewed replacement** on standard input to `python3 -B -m chat.progress save parcel --project "$PROJECT" --replace 1`. Reconcile changed files, refresh source references and check results, and carry forward the history you need. Preserve the original goal and existing rules in order. You can append newly confirmed rules. A successful update returns generation 2. A stale generation fails. If a save was interrupted, use `show` to find which generation survived.

The checkout identity uses its resolved location and the filesystem identities of the root and `.git` entry. A different clone, a move or replacement can make old checkpoints inaccessible. The check compares the commit, branch, index, and metadata including size, identity and timestamps for tracked and nonignored untracked entries. Touching a file or restoring identical bytes can invalidate the checkpoint. Ignored untracked files are outside coverage. Only explicitly listed tracked sources receive a content hash. Use ordinary nonempty UTF-8 files up to 1 MiB each. Symlink sources, unresolved conflicts and submodules are unsupported. The scan rechecks Git state and source metadata but does not lock the project. Review concurrent edits separately.

After checking the Git inventory again, GA1A repeats the file metadata checks and rereads the approved sources last. An edit detected during this comparison cancels the save, resume or handoff. Keep edits paused until you have used the result. A filesystem scan cannot prevent writes after the final check.

## Build a handoff

Supply fresh, approved excerpts from one or more saved source paths and resolve any outstanding decisions again. The helper checks that each excerpt occurs in the corresponding current file and that the checkout matches. The example emits JSON for [the handoff command](CLINE.md#prepare-a-fresh-context).

```sh
python3 -B -m chat.progress handoff parcel --project "$PROJECT" <<'JSON'
{"pending":false,"current":{"labels.py":"release = \"LOT-stone-63\""}}
JSON
```

The output includes only the goal, rules, verified progress, blockers, next step and supplied excerpts with `pending=false`. The helper does not persist excerpts. To count the prepared request, pipe that JSON to `python3 -B -m chat.handoff` with the local bridge running and `GA1A_KEY` set. Counting sends the selected text to the bridge and model server. Review the resulting message before starting a fresh task.

Python clients can call `from chat.progress import progress` and use `progress(project, name, "save", record)`, `progress(project, name, "resume")` or `progress(project, name, "handoff", evidence)`. Supply `replace=1` for an update or deletion of generation 1. The function returns a dictionary and raises on failure. Never treat errors as permission to restart work.

## Plan across modules

Use a plan when several steps depend on one another. You supply the goal, confirmed rules, dependency map, workflow and required checks. GA1A shows which steps can start. You still approve reads, make edits, run tests and review every result. A passing record is your assessment. GA1A never runs check names as commands.

### Start a plan

This example assumes three existing, tracked Python files in `PROJECT`. For a complete disposable demonstration run `python3 -B -m quality.modules63.check` from the GA1A source root.

```sh
python3 -B -m chat.progress save parcels --project "$PROJECT" <<'JSON'
{
  "goal":"Migrate parcel booking to the new pricing helper.",
  "rules":["Keep every leading zero in parcel labels."],
  "pending":false,
  "plan":{
    "baseline":["legacy"],
    "steps":[
      {"id":"weight","work":"Extract units.","workflow":"Review rounding.",
       "files":["weights.py"],"needs":[],"checks":["rounding"]},
      {"id":"label","work":"Review labels.","workflow":"Check formatting.",
       "files":["labels.py"],"needs":[],"checks":["format"]},
      {"id":"booking","work":"Migrate the booking caller.","workflow":"Compare both interfaces.",
       "files":["weights.py","booking.py"],"needs":["weight","label"],"checks":["caller"]}
    ],
    "integration":["legacy","empty order"],
    "results":{}
  }
}
JSON
python3 -B -m chat.progress resume parcels --project "$PROJECT"
```

Start with empty results. Keep the plan fixed under its own task name. Use a new task if the goal, rules, checks or file map must change. List only regular tracked files, including relevant callers. A plan checks file metadata without reading their bodies. All stages depend on the baseline. Integration waits for all module steps. Missing or cyclic dependencies are refused.

### Record what happened

After checking the existing application, record the outcome against the latest generation. The sample assumes the legacy checks passed.

```sh
python3 -B -m chat.progress record parcels --project "$PROJECT" --replace 1 <<'JSON'
{"pending":false,"step":"baseline","result":{"status":"passed","evidence":{"legacy":"All existing cases passed."}}}
JSON
```

This returns generation 2 with `weight` and `label` ready. A failed or blocked step holds back only work that depends on it. For example, if the read was declined, record that outcome without including the file.

```sh
python3 -B -m chat.progress record parcels --project "$PROJECT" --replace 2 <<'JSON'
{"pending":false,"step":"weight","result":{"status":"blocked","evidence":{"rounding":"Read declined."}}}
JSON
```

- `ready` lists available stages in declaration order. `waiting` names missing prerequisites. `blocked` includes failed checks. Inspect the saved evidence with `resume`.
- Use `passed` only after all named checks pass. Supply a reviewed observation for each. For `blocked` or `failed`, give at least one relevant check and reason. Recheck after resolving the issue, or record `"result":null` to reopen a stage and clear dependent results. Reopening grants no approval.
- Record the final `integration` step the same way. Only a checked current record with every agreed application check passing returns `complete: true`. An unchecked `show` is for inspection only.

### Prepare one step

After approving the read, supply a current excerpt for each file in the selected ready step. This example assumes the exact line occurs in the file.

```sh
python3 -B -m chat.progress handoff parcels --project "$PROJECT" <<'JSON'
{"pending":false,"step":"label","current":{"labels.py":"def name(code):"}}
JSON
```

The command verifies the excerpts against the files. It includes the original goal and rules, passed and blocked stage IDs, selected work, workflow, checks and supplied excerpts. Other file contents and detailed check evidence stay private. Pipe the result to [chat.handoff](CLINE.md#prepare-a-fresh-context) for counting or use the [Cline CLI option](CLINE.md#preserve-multiline-handoffs) for multiline code.

### Review changes before continuing

After an edit, pause writes and inspect your changes. Run `python3 -B -m chat.progress review parcels --project "$PROJECT"`. The response lists changed plan files, affected recorded stages, whether a baseline reset is needed, a generation and a workspace digest. To accept the reviewed checkout, run `python3 -B -m chat.progress refresh parcels --project "$PROJECT" --replace GENERATION` with JSON on standard input of the form `{"pending":false,"reviewed":"DIGEST"}`. Substitute the exact generation and digest from that review. A concurrent edit or newer checkpoint invalidates the request.

Changes to a listed file reopen recorded stages using that file, their dependants and integration. Changes to other tracked or nonignored files, a branch switch or a new commit reset the baseline and all recorded results. If a required file disappears or becomes unsafe, inspect the old checkpoint with `show` and reconcile the file map before continuing. Repeat the required checks before recording fresh results. Keep the original project and recovery history available. The helper never undoes an edit.

## Storage and cleanup

Checkpoints are **unencrypted** in the owner-only directory `~/.local/share/qwen4/progress`, outside Git. Protect the directory, terminal output and backups. Each task keeps only its latest complete record, up to 64 KiB including metadata. At most 128 tasks share the directory across checkouts. Each command accepts at most 1 MiB of JSON. Writes use a directory lock, a private temporary file, flush and sync, atomic replacement and directory sync. After a process interruption the next access removes abandoned temporary files. The [recovery test](../quality/progress60/README.md) covers process termination. Hardware failure and power loss remain untested.

After reviewing the current generation, remove that checkpoint explicitly. For example, for generation 2 use

```sh
python3 -B -m chat.progress forget parcel --project "$PROJECT" --replace 2
```

Clean up before moving or removing a checkout. If a record is orphaned or corrupt, stop clients and inspect only the owner-only store locally. Match the exact filename from an earlier `show` or verify the task identity privately before manually removing that single file. Leave unidentified files alone. Deleting a checkpoint does not remove separate Cline history or backup copies.

[Privacy rules](../PRIVACY.md) · [Unit tests](test_progress.py) · [Long-task design](../LONG_TASKS.md#3-save-task-state-outside-the-conversation)
