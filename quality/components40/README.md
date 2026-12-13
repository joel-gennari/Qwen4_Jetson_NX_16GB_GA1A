# Preparing a shared helper during clarification

**Automatic for eligible requests in [Project Chat and the GA1A editor API](../../chat/CHECK_TASK.md#automatic-component-reuse).** Keep the helper separate from any proposed solution. An independent helper went into two of three corrections. The corrected answers and the controls both scored **3/3**. This supports the mechanism. It establishes no general speed or quality gain.

| [Live Jetson pilot](PLAN.md) | Private helper supplied | Corrected | Without helper |
| --- | --- | --- | --- |
| Minutes and fee | Yes | Pass | Pass |
| Seat count and fee | No | Pass | Pass |
| Rebate and fee | Yes | Pass | Pass |

Qwen saw two named files per task. Check task asked a question and completed a private proposal in all three. We let the draft finish before replying. Only the first proposal unambiguously named a policy under the test parser. We chose the other policy there and the predetermined second policy for the other two. These were three explicit decisions, with **one confirmed reversal**. No provisional tool call reached the client. The seat task fell back to ordinary drafting.

The helper requests took 1.20 and 1.13 seconds. Both met the interface and syntax checks, but neither matched the strict reference syntax tree. In [diagnostic replays](diagnose.py) the model assigned the expression to a local variable before returning it. Inlining that one assignment matched each reference. These were new generations. We kept the original misses in the [measurements](../../results/2026-12-13/lab-40/summary.json). Final answers passed the original strict check. No generated Python ran. Providing a reference still requires Qwen to generate the final answer. Compare the [manually partitioned scene](../scene38/README.md), where the viewer could retain an entire object without regenerating it.

## What ran

- [Pilot](pilot.py) used the real editor handler and a Cline-shaped text envelope, with scripted decisions. It checked each final pair of function definitions against a fixed syntax tree. The control dropped the optional helper while preserving the confirmed messages and settings. Cache state varied. No editor had file access during this step.
- [Real Cline CLI 2.14.0](fixture.py) used the [temporary profile launcher](../../chat/cline_session.py), a guarded SSH connection and live Qwen4. It read only the allowed synthetic file and reported its exact contents. The request budgets were 256, 512 and 512. The final request reused 11,623 cached tokens. The client filter allowed only that read and completion. The interactive CLI correction and answer-thinking toggle were tested separately with a scripted model. The VS Code extension was outside the test.
- Boost on the 16 GB Orin NX stayed on MAXN at 32K. The client guard saw at most 51.437 °C and at least 1,633 MiB available. The live and diagnostic jobs each exited cleanly. Verified the same process, libraries, profile, lock release, closed relay and healthy service after each run.

## Verification

```sh
out=results/2026-12-13/lab-40
shasum -a 256 -c "$out/frozen.sha256" "$out/diagnostic.sha256"
python3 -B -m unittest discover -s quality/components40
python3 -B -m unittest discover -s chat
```

For a private repeat follow the [live safety procedure](../../AGENTS.md#run-jetson-experiments-safely). Use [the live client guard](../review27/run) with [relay.py](relay.py) as client.py in a new private directory and verify its manifest. Tunnel workstation loopback 18097 to board loopback 18094 only. From the source root set `PYTHONPATH=chat` and run pilot.py and fixture.py in sequence with Python 3.10+. Signal the relay with an end file and verify shutdown. The separate diagnostic runs used fresh directories. Keep outputs private. Further testing should use unseen, longer tasks with early corrections, genuine tool sequences and caller tests.
