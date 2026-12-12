"""Grade frozen synthetic edits in memory on the client. Never execute or print answers."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from edits import grade, prompts
from effort import trial


def schedule(split, comparison, reverse=False):
    arms = {'penalty': ('full', 'zero'), 'effort': ('high', 'low')}[comparison]
    for i, (task, text) in enumerate(prompts(split).items()):
        for arm in (arms[::-1] if bool(i % 2) != reverse else arms):
            yield task, text, arm


def score(task, stream, start):
    # Reuse the frozen stream timing and signal checks. Retain final content
    # in memory just long enough to grade it, ignoring the three-letter score.
    chunks = []

    def capture():
        for line in stream:
            if line.startswith(b'data: ') and line.strip() != b'data: [DONE]':
                for choice in json.loads(line[6:]).get('choices', []):
                    chunks.append(choice.get('delta', {}).get('content') or '')
            yield line

    measured = trial.measure(capture(), start, '')
    text = ''.join(chunks)
    counts = Counter(re.findall(r'\b[A-Za-z_]\w*\b', text))
    metrics = grade(task, text, measured['finish'])
    return dict(**{k: measured[k] for k in ('observed', 'first_s', 'wall_s', 'generated',
                                            'generation_ms', 'prompt_tokens', 'cached')},
                max_word_count=max(counts.values(), default=0),
                loop=bool(re.search(r'(.{12,128})\1\1', text, re.S)), **metrics)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['dev_penalty', 'dev_effort', 'heldout_penalty',
                                          'heldout_effort'])
    parser.add_argument('--reverse', action='store_true')
    args = parser.parse_args()
    trial.probe()
    for task, text, arm in schedule(*args.phase.split('_'), args.reverse):
        body = trial.payload(text, arm)
        start = time.monotonic()
        with trial.request('v1/chat/completions', body) as stream:
            result = score(task, stream, start)
        print(json.dumps(dict(task=task, arm=arm, sha256=hashlib.sha256(text.encode()).hexdigest(),
                              **result)), flush=True)


if __name__ == '__main__':
    main()
