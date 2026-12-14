"""Matched digit-only GA1A replay, no answers or oracles in the client inputs."""
import json
from pathlib import Path
import sys
from quality.quiz48.ring import question
from quality.adaptive47.prepare import stage
from .bench import checked


def replay(root, prepare, name, prompt, correct):
    requests = [['short',prompt,512],['long',prompt,2048]]
    jobs = [dict(id=name, requests=requests)]
    if prepare:
        stage(root,jobs)
        return
    guard,rows,answers = checked(root,jobs)
    for row,text in zip(rows,answers):
        row['valid'] = text.strip().isascii() and text.strip().isdigit()
        row['correct'] = row['finish']=='stop' and text.strip()==str(correct)
    print(json.dumps(dict(guard=guard,rows=rows),indent=2))


if __name__ == '__main__':
    ring=question(4802,20,6,32)
    replay(Path(sys.argv[2]),sys.argv[1]=='prepare','ring4802',ring['prompt'],ring['dynamic'])
