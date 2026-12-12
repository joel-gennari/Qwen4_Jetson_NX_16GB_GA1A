"""Print aggregate local measurements without exposing source, paths or symbols."""
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from retrieval import private_database, retrieve, rank, vocabulary, scope


def measure(root):
    # Filename proxy from the original project survey. No file contents leave this host.
    files=scope.tracked(root)
    by_key=defaultdict(list)
    for path in files:
        if 'tests' not in path.parts:
            by_key[frozenset(scope.terms(path.stem))].append(path)
    tests=[]
    for test in files:
        if 'tests' not in test.parts or not test.stem.lower().endswith(('test','tests')):
            continue
        key=frozenset(scope.terms(test.stem))
        if key and key in by_key:
            choices=by_key[key]
            impl=min([x for x in choices if x.suffix not in {'.hpp','.h'}] or choices,
                     key=lambda p:(files[p],str(p)))
            tests.append((test,impl))
    # Only report counts on the first retrieval. Later calls reuse the same connection.
    stats=retrieve(root,'player movement camera inventory stock quantity',expand=True)
    stats['selected']=len(stats.pop('selection'))
    result={'total_pairs':len(tests),'pairs_at_4':0,'pairs_at_8':0,'pairs_filename_at_8':0,
            'symbols':0,'definitions_first':0,'definitions_at_4':0,'definitions_at_8':0,'definitions_filename_at_8':0,
            'definition_text_at_4':0,'callers_at_4':0}
    with closing(sqlite3.connect(private_database(root))) as db:
        def ids(keys):
            scores,_=rank(db,keys)
            return sorted(scores,key=lambda p:(-scores[p][0],p))[:8]
        for test,impl in tests:
            target={str(test),str(impl)}
            top=ids(vocabulary(impl.stem))
            result['pairs_at_4']+=target.issubset(top[:4])
            result['pairs_at_8']+=target.issubset(top)
            result['pairs_filename_at_8']+=target.issubset(map(str,scope.ranked(files,impl.stem)[:8]))
        # 24 alphabetically first long symbols with a single definition and one or more other callers.
        # This probes locating a known term. It is not independent semantic ground truth.
        symbols=db.execute("""
            SELECT name,MAX(CASE WHEN role=1 THEN path END) FROM links
            WHERE name NOT LIKE '@%' AND length(name)>=12
            GROUP BY name HAVING SUM(role)=1 AND COUNT(DISTINCT path)>1
            ORDER BY name LIMIT 24
        """).fetchall()
        for name,path in symbols:
            hits=ids(vocabulary(name))
            result['symbols']+=1
            result['definitions_first']+=bool(hits and hits[0]==path)
            result['definitions_at_4']+=path in hits[:4]
            result['definitions_at_8']+=path in hits
            actual=retrieve(root,name,10000,4)
            for row in actual['selection']:
                if row['path'] == path:
                    with scope.read_source(root,Path(path)) as stream:
                        lines=stream.readlines()
                    text=b''.join(lines[row.get('first_line',1)-1:row.get('last_line',len(lines))])
                    result['definition_text_at_4']+=name.encode() in text.lower()
            callers={p for p, in db.execute('SELECT path FROM links WHERE name=? AND role=0 AND path!=?',(name,path))}
            result['callers_at_4']+=bool(callers.intersection(hits[:4]))
            result['definitions_filename_at_8']+=Path(path) in scope.ranked(files,name)[:8]
    print(json.dumps({'refresh':stats,'ranking':result}),flush=True)


if __name__=='__main__':
    for arg in sys.argv[1:]:
        measure(Path(arg).resolve(strict=True))
