# Round 55 · Temporary conversation switching

Read the [frozen comparison](../../quality/switch55/PLAN.md). Run the suites under `quality/switch55`, `jetson/switch55`, `quality/snapshot52`, `jetson/snapshot52` and `chat` first. The [Round 52 manager](../snapshot52/README.md) runs unchanged including the required `snapshot52-` temporary directory prefix. Follow its device checks, launch, cleanup and recovery steps exactly. Substitute only the staging command.

```sh
python3 -B -m jetson.switch55.prepare "$work/batch"
```

Use a fresh directory on both machines for the standalone `--smoke` and again for the full run. Verify the smoke report, dispatch, loaded libraries, complete guard log, clean scratch removal, zero exit and original service restoration before attempting the full comparison. The guarded client emits an aggregate-only report and fixed progress labels in its private client log. Inspect the verdict separately from the launcher exit. Do not expose the slot endpoint outside the isolated trial.

### Memory qualification amendment

The first smoke with the normal checkpoint setting tripped the unchanged one-second guard at 933 MiB. The original profile and service were restored. Test a cap of one context checkpoint on the temporary server only, equally for all arms. Hypothesis: fewer retained checkpoints can keep the six consecutive requests above the 1,200 MiB safety floor. Require a new successful standalone smoke with the same case, grading, snapshot requirements, temperatures and restoration checks before a matched trial. Keep the failed attempt separate. The [wrapper](worker.py) adds this one option to the staged worker. The installed launcher and published Round 52 sources stay unchanged. Remove the wrapper and restore the default staging to undo this amendment.
