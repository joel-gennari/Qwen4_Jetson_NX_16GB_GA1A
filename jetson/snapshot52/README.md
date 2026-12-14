# Round 52 · Isolated Jetson slot trial

The [approved plan](../../ROADMAP.md#jetson-kv-snapshot-trial) covers ordinary, temporary SSD files for synthetic paused slots. A quick return is useful only if correct, isolated continuations beat reprocessing. The target is a median under five seconds for save plus restore across three pairs. Keep transcript replay unless the full decision criteria pass. The [client](../../quality/snapshot52/client.py) checks the short round trip before measuring 25K.

## Offline

From the source root, run `python3 -B -m unittest discover -s jetson/snapshot52` and the client suite. Review the pinned revision, runtime hashes and fixture before staging. [prepare.py](prepare.py) copies the client, scripts and checks into a fresh local folder. No model, prompts from projects or actual slot data belong in the checkout.

## Launch

Wait for the prior evaluation to finish. Complete the [device checks](../../AGENTS.md#run-jetson-experiments-safely) first. Check other jobs, free memory, temperature, free SSD space, SSH, service status and the active boost profile. Allow uninterrupted access. The wrapper holds the normal launch lock during the isolated run, so check progress via the private run directory. A running service restarts with a cold cache. A stopped service stays stopped.

Use Bash from the source root. Start with a fresh directory for the short check. Replace `--smoke` with an empty argument list on a **new** run for the full comparison. A full comparison also runs the short check. Avoid live work following any failed check until the cause and prior state have been verified.

```bash
set -e
umask 077
work=$(mktemp -d)
python3 -B -m jetson.snapshot52.prepare "$work/batch"
d=$(ssh jetson 'cd ~/qwen4 && umask 077 && mktemp -d snapshot52-XXXXXXXX')
[[ $d =~ ^snapshot52-[a-zA-Z0-9]{8}$ ]]
printf '%s\n' "$d" >"$work/remote"
scp -q "$work/batch/"* "jetson:qwen4/$d/"
ssh jetson "cd ~/qwen4 && (nohup bash $d/run --smoke >$d/dispatch 2>&1 </dev/null & echo \$! >$d/pid)"
```

The [manager](manager.py) holds the experiment lock through restoration. It verifies the pinned launcher, server, current boost libraries, template, profile, git revision, free space and guard limits. A serving profile must have one idle slot or be asleep, with no other active client. The manager opens a Linux pidfd on the verified chat PID, rechecks idleness, then signals only that process while holding the launch lock. This requires Linux Python support for `os.pidfd_open` and `signal.pidfd_send_signal`. Restoration uses the installed launcher with descriptor 9 closed. Nothing changes profile selection.

The [one-second guard](../tune/monitor.py) owns the [worker](worker.py) and its children. It stops the isolated process group on a thermal or RAM breach. Only the trial server gets the slot path under its own private run directory. The worker starts the normal boost stack on loopback 18094 and checks actual mapped libraries, slot count and context. The server must become ready in 240 seconds, and the client has one hour. A failed or interrupted run attempts cleanup and restoration before recording an exit status. The manager removes only the scratch directory it created after checking its identity.

## Verify and recover

Inspect `dispatch`, `exit`, `guard.csv`, `loaded`, `command.json`, `server.log`, `client.log` and `report.json` privately. Verify the slot directory has been removed, port 18094 is free, the original profile matches `profile.before`, the lock has been released and SSH is responsive. Verify the original service state against `state.before`. If previously serving, confirm 8094 is healthy and idle. A zero exit means the trial completed. Check the client’s measurement verdict separately.

To cancel, first verify the saved manager PID and command line still match this run. Send SIGTERM to the manager and wait for cleanup. A power loss, SIGKILL or failed restart needs manual verification. If no model job is active, remove only the verified run's leftover snapshot files and restore a previously running, verified profile via `./qwen4 start`. Preserve failure evidence privately. Never upload server logs or snapshot files.
