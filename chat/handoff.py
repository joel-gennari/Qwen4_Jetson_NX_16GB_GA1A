"""Prepare a fresh GA1A task for review from approved JSON on standard input."""
import argparse
from hashlib import sha256
import re
from http.client import HTTPException
import json
import os
import sys

from chat.renewal import Read, Task, bridge_counter, plan


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON field or source.')
        result[key] = value
    return result


def prepare(raw, measure, model='qwen4'):
    record = json.loads(raw, object_pairs_hook=_unique)
    fields = {'goal', 'rules', 'verified', 'blockers', 'next_step', 'current', 'pending'}
    if (not isinstance(record, dict) or set(record) != fields or
            not isinstance(record['rules'], list) or not isinstance(record['current'], dict)):
        raise ValueError('Expected the task fields, rules array and current source map.')
    current = record['current']
    task = Task(record['goal'], tuple(record['rules']), record['verified'],
                record['blockers'], record['next_step'])
    reads = [Read(path, value) for path, value in current.items()]
    result = plan(task, reads, reload=current.__getitem__, measure=measure,
                  pending=record['pending'], model=model, fresh=True)
    # This output may go to an interactive terminal. Reject escape sequences
    # instead of silently modifying the goal, rules or excerpts.
    if any(c not in '\n\t' and (ord(c) < 32 or 127 <= ord(c) <= 159) for c in result.handoff):
        raise ValueError('Cannot display control characters. Review the source range.')
    return result.handoff


def cline_line(opening):
    """Preserve whitespace through Cline CLI's prompt and image-path processing."""
    if re.search(r'</?task\s*>', opening, re.I):
        raise ValueError('Use a text client for excerpts containing Cline task delimiters.')
    body = json.dumps(opening, ensure_ascii=True)
    # Escape path/mention triggers as well as whitespace runs. Keep single spaces readable.
    body = re.sub(r' {2,}|[/@<>]', lambda m: ''.join(f'\\u{ord(c):04x}' for c in m[0]), body)
    digest = sha256(opening.encode()).hexdigest()
    return f'GA1A-HANDOFF-1 {digest} {body}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cline', action='store_true', help='Preserve newlines through Cline CLI')
    parser.add_argument('--port', type=int, default=8095, help='Loopback editor bridge port')
    parser.add_argument('--model', choices=['qwen4', 'qwen4-off'], default='qwen4')
    args = parser.parse_args()
    try:
        count = bridge_counter(os.environ.get('GA1A_KEY'), args.port)
        raw = sys.stdin.buffer.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            parser.error('Narrow the source ranges to keep the input within 1 MiB.')
        opening = prepare(raw.decode('utf-8'), count, args.model)
        print(cline_line(opening) if args.cline else opening)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        parser.error('Expected valid UTF-8 JSON and a valid editor response.')
    except (HTTPException, OSError):
        parser.error('Could not reach the local editor bridge.')
    except (ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
