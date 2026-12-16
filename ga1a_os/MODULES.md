# One headless file module

[GA1A OS step 4](../GA1A_OS.md#4-let-the-owner-extend-it) uses a built-in Python 3.10+ gzip adapter. It compresses one owned regular file of up to 1 MiB to a new sibling `.gz` file, then checks the entire round trip before publication. No shell, root, app store, arbitrary imports, model call or service change. Run on the Jetson as its owner. Keep a single private manager directory per installation outside Git and separate from the work directory. Use trusted local directories on the same volume with other writers stopped. Keep CLI output private. It can contain local names and an approval ID.

## Exercise the CLI

From the package root with the loopback model already idle, run the disposable example. It creates a fresh subdirectory, checks denial while disabled, cancellation and revocation, approves a new operation, verifies its output across process restarts, rejects repeat use and removes the registration. Only counts are printed on success.

```sh
work=$(mktemp -d)
python3 -B ga1a_os/smoke_module.py "$work/example"
```

To review each decision separately, use a new work directory. Inspect the exact scope and digest from `approve` before authorising one `run`.

```sh
work=$(mktemp -d)
printf 'Example\n' > "$work/input.txt"
manager=(python3 -B ga1a_os/manager.py --state "$work/state")
"${manager[@]}" list
"${manager[@]}" add gzip
"${manager[@]}" enable gzip
"${manager[@]}" approve "$work/input.txt" "$work/output.gz"
read -r -p "Approved ID to run once " id
"${manager[@]}" run "$id"
"${manager[@]}" status
"${manager[@]}" disable gzip
"${manager[@]}" remove gzip
```

- **Access.** Adding registers the reviewed adapter disabled. Enabling allows approval of a specific input and output. Every run consumes its approval before dispatch, even if resources fail. Recheck directory identity, input hash and destination absence before publication. The final hard link cannot overwrite an existing file. The owner can use `cancel ID`, `disable gzip` or `remove gzip` to revoke a pending operation. Cancellation before the publication lock prevents output. It cannot undo a completed action. Removal preserves the user's files and last private status.
- **Resource policy.** One operation per manager at a time. On admission and before publication, query loopback port 8094 for model sleep state. Leave a sleeping model asleep. An awake model must report one idle slot. Decline if telemetry is unavailable, monitored temperature reaches 75 °C, available RAM would fall below 1,200 MiB after a 32 MiB allowance or disk has under 8 MiB free. These are provisional budgets for this small example. Checks are snapshots. They cannot reserve hardware, stop unrelated processes or predict peak demand for a new app.
- **Interruption.** A lost process may leave the status `running` with or without an output. Inspect the files, confirm the process stopped, then cancel the ID. A fresh approval requires a free destination. Never resume by replaying the old action. Private scratch files may survive a hard kill.
- **Extension.** Keep the module description and reviewed adapter together. For a new operation, define the name and version, data and permission limits, expected peak demand and independent output check. Test denied access, resource pressure and interrupted publication before enabling it. Installing another Linux application never grants GA1A access. This pilot supports only gzip and trusted owner commands.

Offline checks use injected sensor readings and disposable files. Run `python3 -B -m unittest ga1a_os.test_manager` on the development machine.
