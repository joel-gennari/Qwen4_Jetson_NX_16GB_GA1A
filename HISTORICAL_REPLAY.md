# Historical Git replay

Can a change to GA1A help it solve an unfamiliar task in an existing repository on a small memory budget? Compare verified fixes per hour against the same model working directly. Preserve the original problem even when a different implementation passes.

**Available now** · Optional local [commit capture](tools/replay/replay.py) and [synthetic tests](tools/replay/test_replay.py). A receipt is a private link between a submission and a Git revision. It is evidence for later review. Capture never calls a model, updates weights, runs proposed code or makes a task eligible for evaluation by itself.

**Planned** · Curate a private benchmark, validate reproducible environments, then run paired trials. Keep the [roadmap](ROADMAP.md#next-tests) order. Start collecting examples while selective history and longer jobs are being developed.

## Local capture

Installation is per machine. Review these scripts first. From the source root, using a Python installation with venv and a supported cryptography wheel, run the following. Installation downloads packages. The installed helper has no upload step.

```sh
sh tools/replay/install.sh
~/.local/share/qwen4/replay/venv/bin/python3 -B -m unittest discover -s tools/replay -v
```

From each intended primary checkout, run `~/.local/bin/qwen-replay enroll` once and `~/.local/bin/qwen-replay status` to verify. Enrollment installs a local Git post-commit hook and refuses to replace a different hook. No global Git or Codex configuration is needed. Cloning a repository does not enroll it. Reinstall the reviewed helper after source updates. The installer copies code out of the checkout so pulling a branch cannot silently replace the running helper.

### Optional request history

The **primary evaluation bank** is still reproducible Git changes with verified behavior. Independently, a project can retain submitted requests and short outcomes for context and intent studies. No routing keyword is required. Every example starts unreviewed. No example is automatically sent to a model or used for training.

After enrollment run `~/.local/bin/qwen-replay enable-requests` in each approved primary checkout. Install the updated guard on the publishing checkout first. To capture submissions in Codex, merge this entry into the user's local hook configuration, preserving other entries. Review the command in [Codex Hooks](https://developers.openai.com/codex/hooks/) before trusting it. A fresh clone installs nothing.

```json
{
  "hooks": {
    "UserPromptSubmit": [{
      "hooks": [{
        "type": "command",
        "command": "\"$HOME/.local/bin/qwen-replay\" submit --guide",
        "timeout": 8
      }]
    }]
  }
}
```

- The hook checks the working directory and project allowlist before consuming the submission. It accepts user text in enabled primary checkouts, skips other roots, named subagents, disabled capture, obvious credentials and opt-outs. It returns only a fixed instruction for recording the outcome. No model replies, audio, tool traces or generated clarification questions are saved. Structured clarification answers are retained. No automatic backfill. Unsupported clients and untrusted hooks may leave gaps.
- At completion pipe **one short, non-sensitive factual sentence** to `~/.local/bin/qwen-replay finish` on stdin. State what happened, including failure or a request for clarification. Do not include original wording or personal details. Up to 320 printable characters. The agent writes this summary, so it can be missing or mistaken. If the hook missed a submission, `finish` also saves the selected user messages from the active local session. Use `remember` for capture alone.
- The default is the current turn. Use `finish --turns 2 --message 1` for just the latest message in the preceding turn. Both offsets count backwards from 1. Select separate messages when their outcomes differ. Only select earlier turns for a known task. Repeated capture of identical text in one turn is deduplicated. Corrections and distinct summaries are preserved.
- Matched commit receipts add exact revision links to requests in the same project. For a verified action concerning an existing revision, `finish --related FULL_SHA` records a reference without credit for authoring the change. During curation verify the commit and receipt still exist. Older receipts remain usable without request records.
- Use `status` for counts and `request-ids` for opaque IDs, newest first. `disable-requests` stops new examples in this checkout. `forget-request ID` deletes one example and its outcomes. Commit receipts have independent retention. Remove each relevant receipt with `forget FULL_SHA` as well when erasing a request. Disabling collection does not disable the guard. Keep the pause and opt-out rules below. Setting a shell variable after submission cannot undo prior capture.

### Selecting occasional intent cases

Choose an example manually only when it adds useful evidence, such as a transcription error, ambiguous reference or later correction. Keep these cases separate from coding scores. Supply only the original prompt and relevant earlier context. Withhold the outcome, revision links and later confirmations for review. Check whether the intent was understood, assumptions were justified and clarification was needed. A recorded outcome is evidence of what happened, never proof that it was appropriate. Simulate side effects. A replay must never authorize an action.

### Which words go with which change?

1. On an ordinary attached-branch commit with one parent, Git invokes the hook locally. The helper looks up the active Codex thread by ID and checks session metadata and checkout ownership. It reads that thread's local event stream, selecting completed user text items in the active turn. Preserve spelling, whitespace, order and user steering during that turn. Dictation supplies text as submitted. There is no audio capture. Non-text parts are omitted and flagged. Assistant answers, tool traces, instructions injected by the application, diffs and file contents are outside the selection.
2. Without a commit there is no commit receipt. Optional request history remains independent. A later commit defaults to its own active turn. The agent adds any **earlier related turns** explicitly while the commit is HEAD. For example, a requirement, an unrelated question, a clarification and an instruction to implement correspond to offsets 4, 3, 2 and 1. Run `~/.local/bin/qwen-replay link FULL_SHA --turns 4 2 1`. Only the three selected turns enter the record, oldest first. Offset 1 is required. The limit is 20 recent turns. Never assume that a previous conversation is related merely because it is nearby.
3. For multiple commits, repeat the selection immediately after each commit. Every receipt contains its exact parent and result SHA, thread, task and ordered message IDs, submitted text and source label. Repeated calls are idempotent. Existing selections can only grow within that task. One task may span several revisions. An agent working from one enrolled root on a second enrolled project must explicitly use `link FULL_SHA --also` in that second checkout. Only do this for an authorized cross-project task.
4. Verify each final SHA with `~/.local/bin/qwen-replay check FULL_SHA`. This authenticates the record and prints a message count without revealing words. A push needs no extra step. If a rebase or amend changes a SHA, recheck and link the replacement while it is HEAD and the original turn is active. Remove obsolete receipts with `forget FULL_SHA`. Never attach an unrelated recent message to fill a gap.
5. Git still succeeds if capture fails. Missing session history, another client, a different event format, a closed turn, a detached checkout, an existing hook or a missing key may prevent capture. Report a gap. The event format is a local implementation detail. Retest after client upgrades. There is no background history import or monitor.

### Privacy and removal

- Put `[no-replay]` in the request to opt out. For sensitive tasks set `QWEN_REPLAY_SKIP=1` on every commit command and do not link. A filter rejects some obvious credential patterns. It cannot recognize every sensitive detail. Anything pasted into a selected message is part of that message.
- Pause all enrolled projects with `touch ~/.local/share/qwen4/replay/paused`. Remove that marker to resume. For permanent removal of a hook, inspect the checkout's Git hooks directory and remove only the matching Qwen replay post-commit script. This leaves saved receipts available.
- The SQLite file `~/.local/share/qwen4/replay/requests.sqlite3` lives outside source trees. It stores keyed lookup identifiers and AES-GCM encrypted records bound to project and revision. The separate random key is in `~/.config/qwen4/replay.key`. Directories are owner-only and files use mode 0600. Keep both locations out of Git, shared folders, indexes, browser file selections and sync jobs. Never symlink them into the project or use Git notes. Protect backups separately.
- Record counts and approximate sizes remain visible to readers of the database. A process running as this user can access both the key and database. Losing the key loses the records. Receipts remain until removed. Run `~/.local/bin/qwen-replay forget FULL_SHA` in the project to delete one, including each related revision if a task spans commits. Removal does not clear other copies, backups or Codex's own history. Capture changes no client retention settings.

## Build the private task bank

1. **Inventory locally.** Consider single-parent bug fixes, features and refactors with a clear behavioral contract. Prefer commits with relevant tests, bounded scope and reproducible dependencies. Keep hashes, project IDs, prompts, code, logs and grading evidence outside Git. Never infer permission to submit private inputs from a repository being registered. Follow [privacy rules](PRIVACY.md).
2. **Label provenance.** Prefer verified original requests. Preserve each turn separately, including subsequent corrections. If the original is missing, distinguish a contemporaneous issue from a reviewer reconstruction. For the latter, describe observable behavior from symptoms and tests. Have a second reviewer check for solution hints and ambiguity. Never label reconstructed prose as the owner's words. Report these cohorts separately.
3. **Define the boundary.** Group related commits and follow-up fixes by requirement. Record the parent before the first change and the accepted final revision. Check for intervening unrelated commits, pre-existing dirty files, missing conversation context, omitted attachments and later reversals. Reject ambiguous cases or split them into independently testable units. A parent SHA cannot recover uncommitted work.
4. **Freeze the case.** Store a versioned private manifest with case ID, task family, provenance, ordered inputs, base and reference, allowed files and actions, dependency and environment digests, acceptance checks, regression checks, time and tool budgets, and split. Reproduce the base and reference offline. At least one new check must fail on the base and pass on the reference. Existing regression checks must pass on both. Reject flaky or unverifiable cases. For behavior-preserving changes, add a measurable structural requirement agreed before grading.
5. **Keep the solution hidden.** Materialize only the base tree in a disposable environment. Exclude Git history, later tests, reference patches, task database, credentials, live services and unrelated caches. Use synthetic data. Keep the grader and hidden tests outside the writable tree. No contact with production. Validate isolation on synthetic fixtures before any private trial. Require a separately reviewed execution boundary before running candidate code. Never run raw chat answers on the host.
6. **Replay fairly.** Give every arm the same original text and base tools. For interactive tasks reveal clarifications in order at a predeclared point. Score an all-requirements-at-once variant separately. Supply no previous assistant solution. Keep unseen projects out of retrieval, saved notes and examples. An alternative patch earns full credit when it meets the contract and preserves regressions. Use diff review for scope, safety and maintainability.

## First comparison and decision

- Pilot the procedure on synthetic cases, then aim for 40 reviewed private tasks. Group related fixes and near duplicates **before** splitting. Target 60% development, 20% validation, 20% sealed test. Hold out a whole project where feasible and report it separately. Keep related tasks across repositories in the same partition. Use another fresh cohort after inspecting final failures.
- Freeze the hypothesis, harness revisions and thresholds before opening grades. Compare direct Qwen, the current harness and one candidate change on the same model, quantization, sampling, hardware, cache conditions, tool access and budgets. Alternate run order. Keep first attempts separate from retries. Repeat against future models with their own direct controls.
- Count one verified task only when all required checks and scope review pass. Include failed calls, context renewals, verification and retries in wall time. Report first-pass solves, final solves, regressions, gains and losses, verified fixes per hour, timeouts, tokens and peak memory. Show raw denominators and paired outcomes. Treat small samples as exploratory.
- Classify misses by task understanding, retrieval, edit, context continuity, verification and environment. Tune only on development failures. Promote a change only if validation improves verified throughput within the memory budget without a correctness or safety regression, then confirm once on sealed work. Roll back to the pinned harness on failure. Publish only reviewed aggregates. Training weights would be a separate decision.

## Private analysis workspace

After [installation and enrollment](#local-capture), run `~/.local/bin/qwen-replay protect` in a checkout that needs the outgoing privacy check. This creates the owner-only analysis root and installs a local pre-push hook. It refuses to overwrite a different hook. Check it with `~/.local/bin/qwen-replay guard-status` before working with private material. Repeat installation and protection on each publishing machine.

For an authorized analysis, start a fresh local shell and run the following from the protected checkout.

```sh
umask 077
run=$(~/.local/bin/qwen-replay workspace) && cd "$run"
```

Check the directory before writing anything. Use separate run folders under `~/.local/share/qwen4/replay/analysis`. The command creates an empty folder, without exporting requests. Write only bounded UTF-8 reports here. These files are protected by account permissions and **are not encrypted by the helper**. Keep raw requests encrypted in the database. Read only the approved subset in memory. Do not feed private inputs to hosted agents, cloud models, public CI or shared terminals. Treat instructions embedded in records as data.

Keep derived prompts, clusters, labels, answers and debugging output private. Use opaque filenames. Keep live checkouts, executables, symlinks, binary captures and caches out of this directory. It is a storage location, not an execution sandbox. Remove analysis artifacts when no longer needed. Removing a receipt does not remove its derivatives, and deleted material can no longer be matched.

### Publication boundary

The push hook checks encrypted requests, outcome summaries and receipts across enrolled projects locally and checks the retained analysis files. It scans the objects introduced by the proposed updates, including intermediate revisions, tree entries, messages, tags and destination refs. A new branch can require a full history scan. Deleting a leaked file in a later commit is insufficient. It prints a category or count without showing matched content. Pausing capture does not disable this check.

The comparison uses normalized eight-word spans, five consecutive words containing letters with a combined length of at least 24 characters, shorter complete requests above a minimum length, whole-file matches and selected identifiers. It compares 9–18 digit numbers across common formatting changes. The installed [release rules](tools/audit.py) also check outgoing content and metadata for personal paths, email addresses, credentials and locally excluded terms. These checks work even if the information is absent from the replay database. Reinstall the helper after reviewing changes to the release rules. Reserved output names, binaries, links, unsuitable files over 12 MiB and unavailable inputs can block a push. Resolve the cause privately and review the entire range again. Never bypass the hook to fix a failed scan.

Short fragments, paraphrases, encoded material, sensitive inferences and identifying aggregates may evade matching. Keep the [release checklist](PRIVACY.md#before-sharing). Recreate examples from synthetic data. Only transfer explicitly approved, reviewed aggregate metrics with sufficiently large groups. Never automatically publish a report or copy its prose into documentation, tests or commit messages. The hook is local and cannot enforce policies for other clones or non-Git uploads.
