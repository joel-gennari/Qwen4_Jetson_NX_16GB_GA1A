"""Count attempts before dispatch. Decisions never grant file or execution access."""
from collections import Counter
import hashlib
import json
import re
import sys


def _require(condition):
    if not condition:
        raise ValueError("Invalid retry record or input")


def _step(name):
    _require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name))


def _digest(value):
    _require(isinstance(value, str))
    return hashlib.sha256(value.encode()).hexdigest() if value else ""


def _limits(retries, attempts):
    _require(type(retries) is int and 0 <= retries < 10000)
    _require(type(attempts) is int and 1 <= attempts <= 10000)


def new_state(max_retries=2, max_attempts=64):
    """One JSON ledger per job. The first try does not consume a retry."""
    _limits(max_retries, max_attempts)
    return dict(max_retries=max_retries, max_attempts=max_attempts, attempts=[])


def _outcome(status, check, change):
    _require(status in ("failed", "passed", "interrupted"))
    _require(status != "failed" or check)
    _require(status != "interrupted" or not (check or change))


def validate(state):
    """Reject corrupt state before consuming or granting an attempt."""
    _require(isinstance(state, dict) and state.keys() == {"max_retries", "max_attempts", "attempts"})
    _limits(state["max_retries"], state["max_attempts"])
    rows = state["attempts"]
    _require(isinstance(rows, list) and len(rows) <= state["max_attempts"])
    counts = Counter()
    for index, row in enumerate(rows):
        _require(isinstance(row, dict) and row.keys() == {"step", "evidence", "outcome", "check", "change"})
        _step(row["step"])
        counts[row["step"]] += 1
        _require(counts[row["step"]] <= 1 + state["max_retries"])
        for key in ("evidence", "check", "change"):
            value = row[key]
            _require(isinstance(value, str) and (not value or re.fullmatch("[0-9a-f]{64}", value)))
        if row["outcome"] == "pending":
            _require(index == len(rows) - 1 and not (row["check"] or row["change"]))
        else:
            _outcome(row["outcome"], row["check"], row["change"])


def _decision(state, history, allowed, reason, action):
    return dict(allowed=allowed, reason=reason, action=action,
                remaining_step=1 + state["max_retries"] - len(history),
                remaining_job=state["max_attempts"] - len(state["attempts"]))


def _first_verified_repeat(rows, prior, failures, verified_failures):
    """Both matching failures must come from the host. Never revive an old stall."""
    if not verified_failures or prior[-1] is not failures[-1]:
        return False
    earlier = {r["check"] for r in failures[:-1]}
    if len(earlier) != len(failures) - 1 or failures[-1]["check"] not in earlier:
        return False
    # A spent reservation (including interruption) stays in the ledger, so the
    # repeated check can only be the newest failure once, even after restart.
    latest = failures[-1]
    matches = [i for i, r in enumerate(rows, 1) if r["step"] == latest["step"]
               and r["evidence"] == latest["evidence"] and r["check"] == latest["check"]
               and r["outcome"] == "failed" and r["change"]]
    return len(matches) == 2 and all(i in verified_failures for i in matches)


def decide(state, step, *, evidence="", cancelled=False, verified_failures=()):
    """Check a dependency-ready step. Evidence is a trusted input fingerprint."""
    validate(state)
    _step(step)
    _require(type(cancelled) is bool)
    facts = _digest(evidence)
    rows = state["attempts"]
    history = [r for r in rows if r["step"] == step]

    def stop(reason, action):
        return _decision(state, history, False, reason, action)

    if cancelled:
        return stop("cancelled", "stop")
    if rows and rows[-1]["outcome"] == "pending":
        return stop("pending", "reconcile")
    if history and history[-1]["outcome"] == "passed" and history[-1]["evidence"] == facts:
        return stop("passed", "skip")
    if len(rows) >= state["max_attempts"]:
        return stop("job_limit", "pause")
    if len(history) >= 1 + state["max_retries"]:
        return stop("step_limit", "split_or_pause")

    # Match across intervening strategies. Model wording never establishes progress.
    prior = [r for r in history if r["evidence"] == facts]
    if history and history[-1]["evidence"] != facts and (not facts or prior):
        return stop("stale_evidence", "request_evidence")
    failures = [r for r in prior if r["outcome"] == "failed"]
    interruptions = sum(r["outcome"] == "interrupted" for r in prior)
    for key in ("change", "check"):
        values = [r[key] for r in failures if r[key]]
        if len(set(values)) < len(values):
            if key == "check" and interruptions < 2 and _first_verified_repeat(
                    rows, prior, failures, verified_failures):
                return _decision(state, history, True, "repeat_thinking", "increase_thinking")
            return stop("repeated_" + key, "request_evidence")
    if interruptions >= 2:
        return stop("repeated_interruption", "pause")
    if not history:
        return _decision(state, history, True, "first", "start")
    if not prior and facts:
        return _decision(state, history, True, "new_evidence", "use_evidence")
    return _decision(state, history, True, "retry", "change_approach")


def reserve(state, step, *, evidence="", cancelled=False, verified_failures=()):
    """Mutate in place. Persist the ledger atomically before making the call."""
    decision = decide(state, step, evidence=evidence, cancelled=cancelled,
                      verified_failures=verified_failures)
    if not decision["allowed"]:
        raise ValueError(decision["reason"])
    state["attempts"].append(dict(step=step, evidence=_digest(evidence), outcome="pending",
                                  change="", check=""))
    return len(state["attempts"])


def _pending(state, attempt):
    validate(state)
    rows = state["attempts"]
    _require(type(attempt) is int and 0 < attempt == len(rows) and rows[-1]["outcome"] == "pending")
    return rows[-1]


def preflight(state, attempt, *, change, cancelled=False):
    """Check the candidate before applying an already reserved attempt."""
    row = _pending(state, attempt)
    candidate = _digest(change)
    _require(candidate and type(cancelled) is bool)
    history = [r for r in state["attempts"] if r["step"] == row["step"]]
    if cancelled:
        return _decision(state, history, False, "cancelled", "stop")
    if any(r["outcome"] == "failed" and r["evidence"] == row["evidence"]
           and r["change"] == candidate for r in history):
        return _decision(state, history, False, "repeated_change", "request_evidence")
    return _decision(state, history, True, "candidate", "review")


def finish(state, attempt, *, outcome, change="", check=""):
    """Settle a reservation once, using an independent result or reconciled interruption."""
    row = _pending(state, attempt)
    _require(isinstance(check, str))
    marker = _digest(" ".join(check.split()))
    candidate = _digest(change)
    _outcome(outcome, marker, candidate)
    row.update(outcome=outcome, change=candidate, check=marker)


def _unique(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs))
    return result


def main():
    """Supervised, read-only preview for a supplied job ledger and ready steps."""
    try:
        raw = sys.stdin.buffer.read(4_000_001)
        _require(len(raw) <= 4_000_000)
        data = json.loads(raw, object_pairs_hook=_unique)
        _require(isinstance(data, dict) and data.keys() == {"state", "ready", "cancelled"})
        ready = data["ready"]
        _require(isinstance(ready, dict) and 0 < len(ready) <= 256)
        decisions = {step: decide(data["state"], step, evidence=facts, cancelled=data["cancelled"])
                     for step, facts in ready.items()}
        print(json.dumps(decisions, indent=2))
    except (ValueError, RecursionError):
        sys.exit("Invalid retry preview. Check the ledger, ready steps and cancellation flag.")


if __name__ == "__main__":
    main()
