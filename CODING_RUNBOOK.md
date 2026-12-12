# Running the coding comparisons

The [plan](CODING_PLAN.md) describes what each comparison tests. [Model and storage notes](QUALITY_AND_SSD.md) explain the quality tradeoff. All times are UTC+11 local time. The [journal](JOURNAL.md) is chronological.

## Libraries

From `$HOME/qwen4` on the Jetson, with the pinned llama.cpp Ninja build in place, build the original mixed input library first if absent. Then run the following in a fresh installation with no active server. Avoid replacing evidence in an existing trial.

```sh
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
python build_mixed.py
python build_coding.py
python penalty_check.py sparse shortlist
```

- **mixed** sends the selected attention input to the DFlash2 drafter.
- **sparse** additionally speeds up the repeat, frequency and presence penalties on full ordered arrays.
- **shortlist** adds the restricted 65,536-row projection for the small DFlash2 assistant. The target keeps its complete vocabulary. This is experimental. Keep the pinned runtime and the original library for comparison.
- **fast** is the rejected attention shortcut. It crashed during the first answer. It is excluded from default builds and the chat launcher.
- The [earlier IQ1_M kernel](dot-experiment/README.md) did not improve performance. The tuned profile instead changes three IQ2 formats.

## One trial at a time

Check that the Jetson is idle and there is enough memory. Pause chat with `./Qwen4.command stop` on the Mac first. Run from the installation directory on the Jetson. Use an unused trial name for each attempt. The sample runs the original four prompts, two additional prompts and the controls.

```sh
FRESH=1 nohup ./coding_trial repeat6 shortlist IQ1_M 3 >logs/repeat6.log 2>&1 </dev/null &
```

Check `coding-02/repeat6/record`, `library`, `server.log` and `exit`. Zero means the harness finished. A completed trial can still contain wrong or truncated answers. Inspect the answers before accepting the result. The batch scripts in the results folder are historical commands. They contain original run names and process dependencies. Do not rerun them verbatim.

Use `EDITS=only` to measure just the [maintenance prompts](jetson/edits.py), or `EDITS=1` to include the coding cases afterwards. Add `LOOKUP=1` and pass `--spec-ngram-simple-size-n 8 --spec-ngram-simple-size-m 24` to test lookup. This searches recent tokens for a matching eight-token span and proposes up to 24 following tokens. DFlash2 handles spans without a match. This reuse is distinct from the model's own 11.52 GB n-gram embedding table.

## Profile and recovery

The profile fields are main weights, draft precision and depth, context, CUDA graph chunk size, optional thread count (0 uses the default), optional library and optional lookup length. `--coding` uses the 8K shortlist with no lookup, and `--edits` enables 48-token lookup with an eight-token match. The Mac launcher refuses to change the selection if another profile is running. Keep the chat server stopped when changing the profile. Restore the original setup from the Mac with the following commands.

```sh
./Qwen4.command stop
ssh jetson 'cd ~/qwen4 && cp profile.original profile'
./Qwen4.command --no-browser
```

To restore the newer profile after a rollback, stop the server, copy `jetson/profile` to `jetson:qwen4/profile` with rsync, and use the launcher again. Ensure that the matching library exists before starting.

To collect the public benchmark data, run `./collect_coding.sh` on the Mac. It refreshes [summary.tsv](results/2026-12-12/coding-02/summary.tsv) and [tasks.tsv](results/2026-12-12/coding-02/tasks.tsv). It skips private chat logs, individual server logs and process IDs. For a fresh dated experiment, change the result root on both hosts. `median` is the median of the four individual decode rates. `wall` divides total generated tokens by the summed request durations, including prompt time. `complete` and `parse` count normal stops and functions recognized after Markdown extraction. `same_code` counts exact answer matches to the initial control. Six-task metrics only exist where both additional cases ran. Peak RAM samples include other processes.

## Automatic routing

The original automatic profile uses `auto` in the lookup column and the later profiles use `tuned` (8K) or `project` (32K). That loads the server with both ngram-simple (8-token match, up to 48 proposals) and Q8 DFlash2 (depth 3). The OpenAI-compatible chat endpoint passes its parsed messages to a per-task decision. Only edit tasks populate the speculative lookup history. DFlash2 uses separate cached model features. The pinned server leaves the ordinary attention history intact. The native text completion endpoint can classify a single plain-string prompt too. Chat clients can override one request with a top-level `"qwen4_mode": "coding"` or `"qwen4_mode": "edits"`. The UI requires no setting.

The [Markdown rules](jetson/router/ROUTING.md) are data for the build, independent of the assistant's AGENTS.md. Changes require a rebuild. Only the two action lists are parsed. The server logs a route and task ID. No new prompt text is logged. The match is a heuristic. A multi-action instruction or pasted source outside code fences can affect it.

For a new installation, after building the original pinned runtime, mixed input and shortlist libraries, copy the jetson directory contents into the installation root. The following commands assume the existing Jetson venv and Ninja build.

```sh
cd ~/qwen4
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
python router/build.py r2
router/test r2
```

Build in a fresh revision directory. On this device r2 already exists. To change the rules, use a new revision and update the two matching directory references in the launcher after checking it. The script verifies the pinned commit and recompiles only the server context in the private directory. It links the replacement object before the original static archive. All three automatic profiles prepend this directory to the process library search path. Switching to either fixed profile restores the original server implementation. Neither profile requires any OS changes.

Run `python check_routes.py` then `python check_turns.py` with an idle auto server from the install directory. These issue public synthetic requests and read only the route label from new log lines. Concurrent traffic invalidates the comparison. Save each run to fresh files. The short turn checks evaluate routing only. [Routing check records](results/2026-12-12/auto-03/) include the original responses from the eight speed tests.

## Tuned automatic profile

See [snapshot recovery](snapshots/2026-12-12-auto/README.md) and the [comparison plan](TUNING_PLAN.md). The two new libraries are per-process overrides. Keep the original libraries in place. The launcher checks the two installed [binary hashes](jetson/tuned.sha256) before using them. Stop chat and select `--auto` to drop both changes, or `--tuned` to use both. Other profiles remain independent.

For a fresh build, reproduce the pinned shortlist and router first. Install the [tune directory](jetson/tune/) inside $HOME/qwen4 and the [CUDA experiment](dot-experiment/iq2/) under dot-experiment/iq2. Follow the [T4 instructions](dot-experiment/iq2/FUSED.md) for the CUDA build and device checks. From the Jetson project root, use an unused run directory and build the sampler with the [same compiler flags and unit test](results/2026-12-12/tune-04/compile.sh). The implementation takes the Ninja command for the pinned source and replaces one object in a private output. Use `python tune/build.py sampler compact` once on a clean installation. The rejected server variant used `python tune/build.py server checkpoint`. Never overwrite an existing trial directory.

Run a fresh comparison only with the snapshot in place, the Jetson idle and chat stopped. Use a fresh name for each sample. The first argument to trial names the result and the remaining arguments select overrides. An empty list selects the snapshot itself.

```sh
cd ~/qwen4
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
nohup python tune/monitor.py tune-04/retest.csv ./tune/trial retest fused compact >tune-04/retest.log 2>&1 </dev/null &
```

Check the dispatch log, exit status, loaded files and full eight responses. On the Mac, `./collect_tune.sh` copies public benchmark data and generates timing and parity tables. These tests use fixed prompts and never execute the generated code. Qualify new binaries independently before changing the selected directories or digests. Compiler, toolkit or build path changes can change the file hashes.

## Project profile and long prompts

Build the [T5 kernel](dot-experiment/next/README.md) after the T4 build and deploy the matching sampler. The launcher verifies [project.sha256](jetson/project.sha256) and selects 32,768 tokens with a final physical batch override of 512. Confirm the effective context via /props and the actual loaded libraries in /proc. Stop chat before switching. Run `./Qwen4.command --tuned` to restore the 8K T4 build or `./Qwen4.command --project` for the new profile.

For a fresh isolated run put [check_api.py](check_api.py) in the Jetson context directory alongside [trial](jetson/context/trial) and [probe.py](jetson/context/probe.py). In the Qwen4 installation, with the normal chat stopped and no other workload, run the following using a new name. Omit NEXT=1 for T4.

```sh
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
mkdir -p context-05
NEXT=1 nohup python tune/monitor.py context-05/retest.csv ./context/trial retest 32768 512 api code long >context-05/retest.log 2>&1 </dev/null &
```

Read the dispatch log, exit, loaded files and JSONL outputs. The long probe defaults to three turns. For the additional edit task use hold instead of long. When the other steps are complete, start `nohup python context/probe.py 28000 --edit >context-05/retest/long.jsonl 2>context-05/retest/long.log </dev/null &` and check the five expected lines, including the input digest. Release the isolated server by creating context-05/retest/done. The hold expires after ten minutes. [collect_context.sh](collect_context.sh) imports benchmark data on the Mac. Only the synthetic harness should write to these directories.

## Fast 32K profile and project chat · 2026-12-12

Use the pinned installation above. The earlier T5 server remains available via `./Qwen4.command stop` then `./Qwen4.command --project`. Choose `--fast` after stopping to restore this revision. Keep [profile.fast](jetson/profile.fast) and the [library manifest](jetson/fast.sha256) together. Always confirm /props and process maps. An already running process keeps its loaded code.

For a clean rebuild, follow the [T6 qualification steps](dot-experiment/round6/README.md) after T5 and copy [lab](jetson/lab/) to the Jetson project. The [checkpoint build](jetson/lab/checkpoint.py) extends the existing router. It stops on changes to the upstream source anchor. Use a fresh directory and wait for each detached step to finish. The example below assumes lab-06 and router/r6 do not exist. Preserve previous outputs. The candidate still uses 512 graph nodes, a depth-three Q8 draft and one chat slot.

```sh
cd ~/qwen4
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
umask 077
mkdir lab-06
nohup python tune/monitor.py lab-06/cp.csv nice -n 16 python -B lab/checkpoint.py r6 >lab-06/cp.log 2>&1 </dev/null &
# Check cp.log and verify the independently qualified libraries before proceeding.
sha256sum -c fast.sha256
export CANDIDATE=dot-experiment/round6/t6 TAIL128=1
nohup python tune/monitor.py lab-06/t6.csv ./lab/run t6 1024 3 code long >lab-06/t6.log 2>&1 </dev/null &
```

Read the dispatch log, exit, loaded map, command record, long answers and thermal samples. Compare with T5. Never change hashes just to bypass a mismatch. On an idle server after promotion, run the [live check](jetson/lab/live_check) once and wait for the exit file. Run the [longer coding suite](jetson/lab/sustained.py) separately. Both use only synthetic requests.

```sh
./qwen4 start fast
nohup python tune/monitor.py lab-06/live.csv ./lab/live_check >lab-06/live.log 2>&1 </dev/null &
# After the eight comparisons and seven routing checks have finished successfully
nohup python tune/monitor.py lab-06/sustained.csv python -B lab/sustained.py >lab-06/live/sustained.jsonl 2>lab-06/sustained.log </dev/null &
```

The monitor samples once a second and stops the isolated child process group at 75 °C or below 1,200 MiB available. For live runs this only covers the client. Use [collect_lab.sh](collect_lab.sh) on the Mac to retrieve the recorded synthetic trials. Keep the machine and server otherwise idle during measurements. See [Project Chat](chat/README.md) for testing the Mac client.

## T7 32K and 48K · 2026-12-12

Follow [round seven](ROUND7.md) after reproducing the T6 stack. The [T7 manifest](jetson/t7.sha256) covers both T7 profiles. The only changes in wide are capacity and physical batch. From the checkout use `./Qwen4.command stop` then choose `./Qwen4.command --t7` for 32K or `./Qwen4.command --wide` for 48K. For the previous 32K T6 profile use `./Qwen4.command --fast` after stopping. An existing server keeps the loaded libraries until stopped. The experimental adaptive library stays out of these launch paths. Project Chat queries the running slot capacity every time you send.

## Boost with four draft proposals

The earlier trials expect a T7 runtime whose profile.boost, profile and boost.sha256 all describe T7. Reproduce them only in a private pre-promotion installation. Starting the current launcher with `--t7` restores the previous inference path but keeps the new boost manifest on disk.

1. From the pinned T7 stack, follow the [five-position build and subsequent stages](jetson/five12/README.md), including the three-kernel build, the [down projection](dot-experiment/down14/README.md) and [grouped verification](dot-experiment/group15/README.md). Use the qualified, uninstrumented group15/full library. Keep the counter and profiler builds separate.
2. Extract the stock template from T7 on loopback and follow [the builder instructions](jetson/contracts16/README.md). Install the generated file at `contracts16/contract.jinja` under the runtime root. Keep it private. Run `sha256sum -c boost.sha256` and `sha256sum -c t7.sha256` there.
3. Follow the [guarded comparison](jetson/round16/README.md) before deployment. From the Mac, stop only idle chat and select `./Qwen4.command --boost`. This should load the [pinned files](jetson/boost.sha256), depth four, 32K and r6. Check the loaded paths and [live checks](jetson/promotion16/live.py). Stop idle chat and run `./Qwen4.command --t7` to revert to depth three without guidance. Verify SSH, health, profile, loaded libraries and the idle slot after either change.
