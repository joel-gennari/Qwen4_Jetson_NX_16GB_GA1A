# Round 66 · Stop unproductive retries

[Design](PLAN.md) · [Policy](../../ga1a_worker/retry.py) · [Tests](../../ga1a_worker/test_retry.py) · [Scripted check](check.py) · [Evidence](../../results/2026-12-15/lab-66/summary.json)

A synthetic parcel register lost a leading zero. The same replacement arrived with four different explanations. With three retries available, the cap-only control made four attempts and wrote four times. GA1A reserved two attempts, wrote once and withheld the duplicate. A separate weight step passed. With a new caller example the corrected tag passed, leaving one attempt on that step and one on the job. State was reloaded between attempts. This tests the policy with fixed inputs. No model, editor or device was involved.

## Preview a job

From the repository root, supply a trusted retry record, dependency-ready steps mapped to evidence fingerprints, and the current cancellation flag. This preview evaluates the supplied information only. It does not read a project, run checks or persist state.

```sh
python3 -B -m ga1a_worker.retry <<'JSON'
{
  "state": {"max_retries": 2, "max_attempts": 12, "attempts": []},
  "ready": {"tag": "", "weight": ""},
  "cancelled": false
}
JSON
```

The result for each step contains `allowed`, `reason`, `action`, `remaining_step` and `remaining_job`. The remaining counts are ceilings before the next reservation. A stall can block a step while both counts are positive. Evaluate only the steps whose dependencies have passed. If none are eligible, report the stop reasons and wait for a decision.

## Use the policy in a worker

Use `from ga1a_worker import retry`. A ledger belongs to one job and its approved checkout. Keep it private and outside the checkout. It includes short step identifiers and SHA-256 fingerprints of the check label, candidate and evidence. Hashing offers no confidentiality for predictable inputs.

1. Initialise `state = retry.new_state(max_retries=2, max_attempts=64)`. The per-step allowance is one initial attempt plus 0–9,999 retries. The job cap is 1–10,000 total attempts. Fix both at creation. Choose the cap to cover the planned work, including new steps after a split. Keep cancellation durable in the job controller.
2. Call `retry.decide(state, step, evidence=facts, cancelled=flag)` before scheduling. Use the stable short step ID from the plan. After one failure, change the approach. Repeating a candidate or a failed check under the same evidence, even after intervening work, requires new evidence. Use an immutable fingerprint of independently supplied information such as a new caller input. Reworded prompts, regenerated reports, edits by the worker itself, removing evidence and recycling an older fingerprint do not count. The caller must establish provenance.
3. Under the job lock, call `attempt = retry.reserve(state, step, evidence=facts, cancelled=flag)`. This rechecks the decision, raises `ValueError` on denial and adds a pending attempt in place. Atomically persist the whole record before dispatch. The attempt ID is its one-based index. Never restore an earlier ledger when rolling back source.
4. Before applying an edit, call `retry.preflight(state, attempt, change=candidate, cancelled=flag)`. Supply a stable string or digest of the intended result, independent of the explanation. Preserve significant whitespace. A repeated candidate is withheld. Record it with `retry.finish(state, attempt, outcome="failed", change=candidate, check="duplicate")`. A candidate that passes this gate still needs the user's required write and tool permissions.
5. Recheck cancellation before side effects. Record independent verification via `retry.finish(state, attempt, outcome="failed", check=check_id, change=candidate)` or `outcome="passed"` and persist. Use a stable failed assertion identifier independent of incidental wording and timing. With no edit, omit change. Only a verified pass qualifies. A changed dependency can reopen a step with new evidence under the original caps.
6. On restart validate the ledger with `retry.validate(state)`. An unresolved reservation blocks dispatch until its effects are reconciled. Complete the pending attempt with its actual result. Use `outcome="interrupted"` alone after confirming no side effect occurred. A second such interruption under the same evidence pauses the step. No exception grants a retry or refunds a reservation.

Prefer another independent step while a failed step waits for evidence or reaches its cap. Ask for a narrower task or a decision when no independent work remains. Stop the entire job on cancellation or job exhaustion. This policy does not authenticate the caller, establish workspace identity, verify code, save records or infer permission to act.

## Reproduce

```sh
python3 -B -m unittest ga1a_worker.test_retry
python3 -B -m quality.stall66.check | diff - results/2026-12-15/lab-66/summary.json
```
