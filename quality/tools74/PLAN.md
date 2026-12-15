# Additional checks on the 32K Jetson

## Definition and caller preview

If the 36-project retrieval screen qualifies, compare the same eight additional [synthetic lookups](callers.py) with the existing index ranking and with import tracing. Each asks for an argument and the resulting value across two Python files, including aliases and distractors. The labels are fixed independently of retrieval. Four files and 10,000 bytes per query. Use the same source rendering and original question. Alternate which ranking goes first. Count the whole typed JSON array once per task. Report lost solves, exact answers, tokens, time and cutoffs. Require more correct answers without losing an existing solve to recommend the preview for these requests. This test excludes interactive permissions. Leave existing retrieval and Cline defaults unchanged.

Run only synthetic fixtures. On idle boost72 follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely). Use one guarded client with hashed inputs, off-device labels, greedy seed 1, cold prompts, Short thinking (512 within 3,072), 32K IQ1_M. Launch with `python3 -B -m quality.tools74.callers NEW_PRIVATE_DIRECTORY`. Check profile, dispatch, slot, exits, telemetry and health again after the run. Keep only the returned counters, hashes and scores. No generated code runs. Stop the client to roll back. No server changes.
