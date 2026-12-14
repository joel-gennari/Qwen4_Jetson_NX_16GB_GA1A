"""Replay the two affected browser requests, without confirming any assumptions."""
import json
from pathlib import Path
import sys
from .cases import CASES
from .paths import prepare
from quality.adaptive47.prepare import manifest


def recheck(root):
    prepare(root)
    jobs = []
    for case in CASES:
        if case['id'] in ('payment','clear'):
            for prefix in ('','/'+case['skill']+' '):
                jobs.append(dict(id=case['id'],skill=case['skill'],path='browser',
                                 question=prefix+case['question']))
    (root/'jobs.json').write_text(json.dumps(jobs))
    client = root/'client.py'
    code = client.read_text().replace("return '', 'asked'", "return check['understanding']['ask'], 'asked'", 1)
    client.write_text(code)
    manifest(root)


if __name__ == '__main__':
    recheck(Path(sys.argv[1]))
