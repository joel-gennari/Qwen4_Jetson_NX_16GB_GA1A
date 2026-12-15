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

## Storage and cleanup

Checkpoints are **unencrypted** in the owner-only directory `~/.local/share/qwen4/progress`, outside Git. Protect the directory, terminal output and backups. Each task keeps only its latest complete record, up to 64 KiB including metadata. At most 128 tasks share the directory across checkouts. Each command accepts at most 1 MiB of JSON. Writes use a directory lock, a private temporary file, flush and sync, atomic replacement and directory sync. After a process interruption the next access removes abandoned temporary files. The [recovery test](../quality/progress60/README.md) covers process termination. Hardware failure and power loss remain untested.

After reviewing the current generation, remove that checkpoint explicitly. For example, for generation 2 use

```sh
python3 -B -m chat.progress forget parcel --project "$PROJECT" --replace 2
```

Clean up before moving or removing a checkout. If a record is orphaned or corrupt, stop clients and inspect only the owner-only store locally. Match the exact filename from an earlier `show` or verify the task identity privately before manually removing that single file. Leave unidentified files alone. Deleting a checkpoint does not remove separate Cline history or backup copies.

[Privacy rules](../PRIVACY.md) · [Unit tests](test_progress.py) · [Long-task design](../LONG_TASKS.md#3-save-task-state-outside-the-conversation)
