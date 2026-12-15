# Round 76 · two approved worker edits

From the repository root, use a separately installed, trusted Ruff 0.14.10 executable outside the project. See [worker setup and contracts](../../ga1a_worker/README.md#optional-json-contracts).

```sh
python3 -B -m quality.worker76.check /absolute/path/to/ruff
```

The [scripted check](check.py) starts a loopback provider, creates a disposable checkout and invokes each worker command in a separate process. A Python typo triggers F821. A string in an integer field triggers the type rule at `/size`. Both retries receive specific diagnostics. Only the two corrections reach approval, each file stays unchanged until its own digest is approved and the second step reads the committed first edit. The job finishes in four attempts with independent checks on both files.

This tests the worker protocol. The fixture supplies each correction, so it cannot measure whether a model would fix either defect. A contract can admit many values. Keep a separate test for the right value.
