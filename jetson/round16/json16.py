"""Private fixed-depth screen, run beside trial16.py. Never execute completions."""
from pathlib import Path
import hashlib
import json
import sys
import urllib.request

GUIDANCE = {
    'current': 'Return raw JSON only, without Markdown fences or commentary.',
    'pilot4': 'Compute the result step by step internally. Double-check all boundary conditions. Return only the requested JSON array with no formatting or explanation.',
    'pilot2': 'Evaluate the expression carefully. For sequences, check the first and last elements and the step. Respond with a bare JSON array, without code fences.',
    'literal': 'Evaluate the request exactly. Your entire response must be the requested JSON array, starting with [ and ending with ].',
    'verify': 'Check each candidate element in order. Verify the length and values of the result. Return a bare JSON array without an object wrapper, prose, or code fences.',
    'shape': 'Respond with a single JSON array. Check the result internally before answering. Do not add keys, labels or Markdown.',
    'trace': 'For calculations, trace each operation and preserve order and repetitions. Respond only with the JSON array itself. Never use a wrapper object or code fence.',
    'precise': 'Return one JSON array only. Start with [ and end with ]. Follow Python semantics exactly. Preserve negative inputs and duplicates unless the operation removes them.',
    'order': 'Produce the requested array in valid JSON. Preserve order and multiplicity. Include all matching elements. No prose or Markdown.',
    'bare': 'Output the array directly, without an enclosing object. Use valid JSON. Before answering, check the first and last elements and ensure no elements are omitted.',
    'concise': 'Reply with only the JSON array, e.g. [1, 2, 3]. No code block, explanation or object.',
    'iterate': 'Compute precisely. Consider every element, including repeated values. Output only the requested JSON array, starting with [ and ending with ].',
}


def tasks():
    from pairs import extra, JOBS
    from cases import JSON_CHECKS
    return [list(extra(k))[1][0] for k in JOBS] + list(JSON_CHECKS)


def ask(task, hint):
    name, prompt, limit, _ = task
    data = dict(model='qwen4', messages=[dict(role='system', content=hint), dict(role='user', content=prompt)],
                stream=True, cache_prompt=False, max_tokens=limit, temperature=0, seed=1)
    req = urllib.request.Request('http://127.0.0.1:18094/v1/chat/completions',
                                 json.dumps(data).encode(), {'Content-Type': 'application/json'})
    pieces, stop, timing = [], None, {}
    with urllib.request.urlopen(req, timeout=180) as stream:
        for line in stream:
            if not line.startswith(b'data: '):
                continue
            if line.strip() == b'data: [DONE]':
                break
            event = json.loads(line[6:])
            if 'error' in event:
                raise ValueError('Generation failed')
            timing = event.get('timings') or timing
            for choice in event['choices']:
                pieces.append(choice.get('delta', {}).get('content') or '')
                stop = choice.get('finish_reason') or stop
    if stop not in ('stop', 'length') or timing.get('cache_n') != 0 or not timing.get('predicted_n'):
        raise ValueError('Unexpected cache, timings or stop reason')
    return dict(case=name, finish=stop, answer=''.join(pieces))


def measure(log, _):
    for variant, hint in GUIDANCE.items():
        for task in tasks():
            offset = log.stat().st_size
            row = ask(task, hint)
            with log.open('rb') as stream:
                stream.seek(offset)
                routes = [s.split(b'qwen4_route=')[1].split()[0] for s in stream if b'qwen4_route=' in s]
            if routes != [b'coding']:
                raise ValueError('Unexpected route')
            print(json.dumps(dict(variant=variant, **row)), flush=True)


def review(path):
    from quality.round16.score import json_status
    with path.open() as src:
        for variant in GUIDANCE:
            counts = []
            for name, _, _, truth in tasks():
                row = json.loads(next(src))
                if (row['variant'], row['case']) != (variant, name):
                    raise ValueError('Wrong case order')
                label = json_status(row['answer'], truth) if row['finish'] == 'stop' else 'cutoff'
                counts.append(label)
                print(variant, name, label, hashlib.sha256(row['answer'].encode()).hexdigest())
            print(variant, counts.count('pass'), '/', len(counts))
        if next(src, None) is not None:
            raise ValueError('Unexpected rows')


if __name__ == '__main__':
    if sys.argv[1] == '--score':
        root = Path.cwd()
        sys.path[:0] = [str(root / p) for p in ('.', 'jetson', 'jetson/round12', 'quality/round16')]
        review(Path(sys.argv[2]))
    else:
        import trial16 as trial
        if len(tasks()) != 6 or trial.DEPTH['B'] != 4:
            raise ValueError('Unexpected cases or depth')
        if sys.argv[1] != '--preflight':
            trial.compare.trial(Path(sys.argv[1]).resolve(), 0, schedule=[('B', [])],
                                libraries=trial.LIBS, depth=4, measure=measure)
