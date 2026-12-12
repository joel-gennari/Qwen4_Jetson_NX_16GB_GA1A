"""Metadata-only lower bound on the cost of combining a test with its namesake."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from scope import terms, tracked, read_source
import subprocess


def compare(files,root=None):
    by_name = defaultdict(list)
    cases = []
    for path in files:
        key = frozenset(terms(path.stem))
        if not key:
            continue
        if 'tests' in path.parts:
            if path.stem.lower().endswith(('test', 'tests')):
                cases.append((path,key))
        else:
            by_name[key].append(path)

    # Use the smallest matching implementation if there is ambiguity. Skip
    # declarations when an implementation exists, allow header-only C++.
    pair_sizes = []
    matches_by_path=[]
    for test,key in cases:
        matches = by_name[key]
        if matches:
            bodies = [p for p in matches if p.suffix not in {'.h','.hpp','.hxx'}]
            body=min(bodies or matches,key=lambda p:(files[p],str(p)))
            matches_by_path.append((test,body))
            pair_sizes.append(files[test]+files[body])
    result = {'named_tests':len(cases),'matched':len(pair_sizes)}
    for context in (8,16,32,64):
        # A sensitivity calculation, not tokenizer measurements.
        budget = (context-4)*1024*3
        result[f'{context}K_fit_scenario'] = sum(n <= budget for n in pair_sizes)
    if root is not None:
        texts=[]
        for pair in matches_by_path:
            items=[]
            for path in pair:
                with read_source(root,path) as f:
                    items.append(f.read().decode('utf-8',errors='replace'))
            texts.append(items)
        # Send to a local stdin pipe only. Output consists exclusively of counts.
        js="""import {count} from './count.mjs';
        import {readFileSync} from 'node:fs';
        console.log(JSON.stringify(JSON.parse(readFileSync(0,'utf8')).map(([a,b])=>count(a)+count(b))))"""
        totals=json.loads(subprocess.check_output(['node','--input-type=module','-e',js],
                          cwd=Path(__file__).resolve().parent,input=json.dumps(texts).encode()))
        for k in (8,16,32,64):
            result[f'{k}K_fit_bpe']=sum(n <= (k-4)*1024 for n in totals)
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--count', action='store_true',help='Count matched pairs locally with count.mjs')
    args = parser.parse_args()
    print(json.dumps(compare(tracked(args.root.resolve(strict=True)), args.root.resolve(strict=True) if args.count else None),indent=2))
