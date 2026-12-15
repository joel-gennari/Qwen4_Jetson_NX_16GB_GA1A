"""Scripted, disposable comparison against a limit-only retry loop."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ga1a_worker import retry


def check():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        control = root / "control.txt"
        candidate = root / "candidate.txt"
        ledger = root / "attempts.json"
        original = "Parcel 7"
        expected = "Parcel 007"
        for path in (control, candidate):
            path.write_text(original)
        proposals = [
            ("Pad the tag", "Parcel 07"),
            ("Keep zeros at the start", "Parcel 07"),
            ("Use the original display width", "Parcel 07"),
            ("Keep two digits", "Parcel 07"),
        ]
        for _, replacement in proposals:
            control.write_text(replacement)
            if control.read_text() == expected:
                raise AssertionError("Control unexpectedly passed")

        def save(state):
            ledger.write_text(json.dumps(state))

        def resume():
            return json.loads(ledger.read_text())

        state = retry.new_state(max_retries=3, max_attempts=5)
        save(state)
        writes = 0
        for _, replacement in proposals:
            state = resume()
            status = retry.decide(state, "tag", evidence="original")
            if not status["allowed"]:
                break
            attempt = retry.reserve(state, "tag", evidence="original")
            save(state)
            gate = retry.preflight(state, attempt, change=replacement)
            if gate["allowed"]:
                candidate.write_text(replacement)
                writes += 1
                if candidate.read_text() == expected:
                    raise AssertionError("Bad proposal unexpectedly passed")
            retry.finish(state, attempt, outcome="failed", change=replacement,
                         check="printed tag" if gate["allowed"] else "duplicate")
            save(state)

        state = resume()
        stall = retry.decide(state, "tag", evidence="original")
        if stall["reason"] != "repeated_change" or writes != 1:
            raise AssertionError("Repeated write was not stopped")
        before = len(state["attempts"])
        attempt = retry.reserve(state, "weight")
        save(state)
        fixture = root / "weight.txt"
        fixture.write_text("500")
        if int(fixture.read_text()) != 500:
            raise AssertionError("Independent task failed")
        retry.finish(state, attempt, outcome="passed", change="500")
        save(state)

        state = resume()
        facts = "caller example 003"
        attempt = retry.reserve(state, "tag", evidence=facts)
        save(state)
        corrected = "Parcel 007"
        if not retry.preflight(state, attempt, change=corrected)["allowed"]:
            raise AssertionError("Correction blocked")
        candidate.write_text(corrected)
        if candidate.read_text() != expected:
            raise AssertionError("Correction failed")
        retry.finish(state, attempt, outcome="passed", change=corrected)
        save(state)
        final = retry.decide(resume(), "tag", evidence=facts)
        if final["reason"] != "passed" or before >= len(proposals):
            raise AssertionError("Correction or early stopping failed")

        return dict(control=dict(attempts=len(proposals), writes=len(proposals)),
                    before_evidence=dict(attempts=before, writes=writes, stop=stall["reason"]),
                    independent_passed=retry.decide(resume(), "weight")["reason"] == "passed",
                    correction_passed=True, remaining_step=final["remaining_step"],
                    remaining_job=final["remaining_job"])


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
