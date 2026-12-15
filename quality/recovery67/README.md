# Round 67 · Verify and recover one approved edit

[Design](PLAN.md) · [Implementation](../../ga1a_worker/recovery.py) · [Tests](../../ga1a_worker/test_recovery.py) · [Aggregate results](../../results/2026-12-15/lab-67/summary.json)

The [disposable check](check.py) terminated a subprocess immediately after exchanging the files and before recording the outcome. A new process identified the applied file, retained its inode on a repeat request and required independent checks before marking it verified. A second edit passed a local check and failed the regression check. An interruption immediately after the reverse exchange still restored the original verified inode. Editing the file before recovery produced a conflict and preserved the manual content.

Run from the source checkout with Python 3.10 or later.

```sh
python3 -B -m unittest ga1a_worker.test_recovery
python3 -B -m quality.recovery67.check | diff - results/2026-12-15/lab-67/summary.json
```

## Supervised use

Choose a dedicated isolated copy of the project. Keep the journal in a trusted, private directory **outside every checkout on the same local filesystem**. One journal identifies one set of approved file paths and one workspace. The parent directory must already exist. The journal directory is created with mode 0700. Restrict the journal's parent to the same user. File contents, checks and draft changes are private, unencrypted data. Keep this folder out of Git and untrusted backups.

This example uses a disposable directory and two explicit checks. Only approve a change after reviewing its complete diff and associated checks.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from ga1a_worker.recovery import Workspace

with TemporaryDirectory() as scratch:
    root = Path(scratch) / "project"
    root.mkdir()
    (root / "tag.txt").write_text("7")
    ws = Workspace(root, root.parent / "journal", ["tag.txt"])
    texts, snapshot = ws.capture()
    checks = [dict(id="digit", path="tag.txt", contains="7"),
              dict(id="width", path="tag.txt", exact="007")]
    approval = ws.propose("tag.txt", "007", expected=snapshot, checks=checks)
    print(ws.diff())
    if input("Approve this example? [y/N] ") == "y":
        if ws.apply(approval)["phase"] == "applied":
            print(ws.verify()["phase"])
    else:
        ws.rollback(approval)
```

- Use an approved, independently supplied check list. Each item needs a distinct short `id`, an approved `path` and exactly one of `sha256` (lowercase), `contains` (nonempty string), `exact` (string), `json` (expected JSON data) or `python_syntax` (true). Include a check for the changed file. Use `ws.check(checks)` for additional baseline, caller and application checks. It returns failing IDs. A passing check proves only its own assertion.
- Python syntax uses a fixed isolated compiler invocation, with a five-second timeout. It never runs the candidate. JSON rejects duplicate keys. Check names, file content and model output cannot select a program, interpreter option or command. This API has no shell or arbitrary test runner. Syntax and text matching alone cannot establish functional correctness.
- Supply the exact reviewed digest to `apply`. Approval is the responsibility of the caller. Reopening a workspace and calling `reconcile()` grants no permissions. For `proposed`, request a fresh decision. For `applied`, call `verify()` to check the changed files. For `failed`, inspect the failure and obtain explicit approval before `rollback(digest)`. The same rollback operation can discard a pending proposal. A verified change cannot be undone using its old approval. A subsequent revision needs a new proposal.
- Treat `conflict`, invalid state or any I/O error as a stop. Inspect both the workspace and the preserved journal images before taking further action. Recheck the workspace before accepting a previous result. A record's `last_verified` contains the last passing digest and snapshot hashes, which may differ from the current files. The worker can compare the recorded proposal's before and after text with `diff()`. After a verified step, closing that transaction leaves the verified file in place. The next proposed edit preserves that file as its rollback image. This is single-step recovery, not a full history or a replacement for project backups.

## Scope and limits

Each transaction changes one existing, owner-writable regular UTF-8 file. The allowed working set has at most 1,024 explicitly named files of up to 1 MiB each, 16 MiB total. Hidden components, links, alias collisions, traversal, set-ID files, and targets writable by group or others are refused. The worker saves ordinary mode bits. It does not copy extended attributes, ACLs or platform-specific metadata. Keep the workspace isolated and use files that do not require these attributes.

An exclusive advisory journal lock serializes cooperating clients. Before the atomic exchange the worker records durable intent, current and candidate identities, checks, text and content hashes. Recovery checks both names and the whole approved set to distinguish pre-exchange and post-exchange states. The implementation requires macOS `renameatx_np` with `RENAME_SWAP` or Linux `renameat2` with `RENAME_EXCHANGE`. Unsupported filesystems stop without an overwrite fallback. The process interruption test ran locally on macOS. Power-loss and filesystem-failure recovery are unqualified.

Keep other writers stopped. The file swap protects both directory entries at the transition. It cannot lock out a noncooperating same-user writer. An observed late replacement is exchanged back if the candidate is still present. A changed backup or different identity blocks recovery. Files already open in other processes can still receive writes after their name moves, and metadata checks cannot eliminate all races after inspection. The checksum detects accidental corruption and is not authentication against a malicious writer. The journal retains one transaction, removing unchanged rollback images after settlement. Hard stops during preparation can leave unused temporary files. Inspect any abandoned or conflicting state before manually retiring it. The application never deletes an unrelated file as cleanup.
