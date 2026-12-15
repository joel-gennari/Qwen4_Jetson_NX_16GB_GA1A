"""Replay the original solver messages plus a fixed reminder. No interpreter rerun."""
import hashlib
import json


def fingerprint(body):
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def run(job, send):
    for stage, body in job['requests']:
        send(stage, body)
