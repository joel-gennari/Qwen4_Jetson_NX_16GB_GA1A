from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quality.search23 import cases as c, evaluate as trial
from quality.search23.workflow import JOBS


def measurements(xs):
    """Alternative oracles for all 12 list transforms in RULES order."""
    balance = valleys = repeated = longest = cropped = cost = last = suffix = 0
    even = keys = neutral = rain = wait = burst = 0
    zeros = start = current = high = 0
    seen = set()
    for i, x in enumerate(xs):
        if balance >= 0 and balance+x < 0:
            valleys += 1
        balance += x
        if x in seen and xs[i-1]!=x:
            repeated += 1
        if x < 0:
            start,zeros = i+1,0
        elif x==0:
            zeros += 1
            while zeros > 1:
                zeros -= xs[start]==0
                start += 1
        longest = max(longest,i+1-start)
        if i>=2 and xs[i]==xs[i-1]==xs[i-2]:
            cropped += 1
        cost += abs(last-x)
        last = x
        if i and i+1<len(xs):
            # Count the horizontal water levels trapped at this index.
            for h in range(x+1,max(xs)+1):
                rain += any(v>=h for v in xs[:i]) and any(v>=h for v in xs[i+1:])
        if x%2==0:
            even += current*(current+1)//2
            current = 0
        else:
            current += 1
        if x not in seen:
            keys += len(xs)-1-xs[::-1].index(x)-i
        seen.add(x)
        if x>0:
            high = max(high,x)
        else:
            burst += high
            high = 0
    record = None
    for x in reversed(xs):
        if record is None or x>record:
            suffix += 1
            record = x
    if xs:
        ready = min(xs)
        for arrival in sorted(xs):
            ready = max(ready,arrival)
            wait += ready-arrival
            ready += 1
    counts = {0:1}
    balance = 0
    for x in xs:
        balance += x
        neutral += counts.get(balance,0)
        counts[balance] = counts.get(balance,0)+1
    return (valleys,repeated,longest,cropped,cost+abs(last),suffix,rain,wait,even,
            keys,neutral,burst+high)


def conversions(n):
    """Independent arithmetic checks for all conversion rules."""
    sizes = [0]
    for k in range(1,n+1):
        choices = [sizes[k-d]+1 for d in (5,8) if k>=d and sizes[k-d]!=-1]
        sizes.append(min(choices,default=-1))
    return (
        sum(7 for _ in range(1,n,3)),
        next(i for i in range(9) if (n+i)//4%2 and (n+i)%4==0),
        (n//7)*4 + min(n%7,4),
        sum(k%10==2 or k//10==2 for k in range(1,n+1)),
        6*round(n/6),
        sum((i%4==0)!=(i%6==0) for i in range(1,n+1)),
        sizes[n],
        sum(6 if k%12==0 else 3 for k in range(4,n+1,4)),
        sum(5 if n-i<=2 else 8 for i in range(0,n,5)),
        (int(n**0.5)+1)**2,
        sum(2 if k%20==0 else 1 for k in range(4,n+1,4)),
        3*(n//9) + (n%9>0) + (n%9>2) + (n%9>5),
    )


class SearchTests(unittest.TestCase):
    def test_frozen_domains(self):
        self.assertEqual(len(c.TASKS),12)
        self.assertEqual(len(trial.BANK),12)
        for task,request in zip(c.TASKS,JOBS):
            n = task[0]
            self.assertEqual(request['name'],n)
            self.assertEqual(set(request),{'arm','name','part','text'})
            self.assertNotIn('expected',request['text'])
            self.assertEqual(sum(len(q[-2])+len(q[-1]) for q in task[2:]),110)
            self.assertEqual(sum(map(len,c.SEARCH[n])),157)
            for fn,screen in zip(task[2:4],c.SEARCH[n]):
                rows = fn[4]+fn[5]+screen
                self.assertEqual(len(rows),len({str(args) for args,y in rows}))
                self.assertTrue(all(type(y)==int for args,y in rows))
                self.assertEqual(len(fn[4]),4)
            self.assertEqual([args for args,_ in task[2][4][:2]], [args for args,_ in task[4][2]])

    def test_oracles(self):
        for xs in c.PUBLIC_LISTS+c.HELD_LISTS+c.SEARCH_LISTS:
            self.assertEqual(tuple(a(xs) for a,*_ in c.RULES),measurements(xs),xs)
        for n in range(91):
            self.assertEqual(tuple(b(n) for *_,b in c.RULES),conversions(n),n)
        for i,t in enumerate(c.TASKS):
            for (xs,),y in t[4][2]+t[4][3]:
                self.assertEqual(y,conversions(measurements(xs)[i])[i])
            self.assertTrue(any(len(xs)!=y for (xs,),y in t[2][4]))
            self.assertTrue(any(n!=y for (n,),y in t[3][4]))

    def test_feedback_excludes_hidden(self):
        n = c.TASKS[0][0]
        ok = dict(checks=['pass']*4+['hidden_failure'])
        src = {n:['private_partner','reviewed_source']}
        row = dict(name=n,results=[ok,ok,ok])
        self.assertEqual(trial.visible(row),[])
        hit = dict(results=[dict(status='pass'),dict(status='wrong',checks=['pass','wrong'])])
        job, = trial.plan([row],{n:hit},src)
        self.assertEqual(job['budget'],512)
        self.assertEqual(job['part'],1)
        self.assertNotIn('hidden_failure',job['text'])
        self.assertNotIn('private_partner',job['text'])
        self.assertIn('reviewed_source',job['text'])
        row['results'][2] = dict(checks=['wrong','pass','secret'])
        self.assertEqual(trial.visible(row),[1])
        job, = trial.plan([row],{},src)
        self.assertNotIn('secret',job['text'])
        self.assertIn('(wrong)',job['text'])
        self.assertIn('(pass)',job['text'])

    def test_search_correction_replay(self):
        # Reviewed handwritten fixtures, executed by the same restricted worker.
        task = c.TASKS[0]
        n = task[0]
        a = '''def valley_days(xs):
    count = 0
    bal = 0
    for x in xs:
        count += bal >= 0 and bal+x < 0
        bal += x
    return count
'''
        b = 'def arrears(n):\n    return 7*((n+1)//3)'
        initial = a+b+' if n!=3 else 0'
        with TemporaryDirectory() as tmp, patch.object(trial,'JOBS',JOBS[:1]), patch.object(trial,'BANK',{n:task}):
            root = Path(tmp)
            out = root/'grade'
            out.mkdir()

            def batch(stage,job,answer):
                folder = root/stage
                folder.mkdir()
                (folder/'exit').write_text('0')
                probe = dict(context=32768,distinct_controls=True,presence_penalty=1.5)
                row = dict(job,prompt_sha256=trial.e.digest(job['text']),answer_sha256=trial.e.digest(answer),
                           route='edits',cached=0,finish='stop',wall_s=1.0,tokens=12,generation_ms=800,
                           limit=512 if stage=='first' else 1536,observed=stage!='first')
                del row['text']
                trial.e.save(folder/'rows.jsonl',[probe,row])
                trial.e.save(folder/'answers.private',[answer])

            batch('first',JOBS[0],initial)
            job, = trial.prepare(root,out)
            self.assertIn('arrears(3)',job['text'])
            batch('next',job,b)
            trial.finish(root,out)
            result = trial.summary(out)
            self.assertEqual(result['caught_by_search'],[n])
            self.assertEqual(result['four']['requests'],1)
            self.assertEqual(result['search']['requests'],2)
            self.assertEqual(result['search']['solves'],1)
            self.assertEqual(result['failed_retests'],[])
            for path in out.iterdir():
                self.assertNotIn('def ',path.read_text())
                self.assertNotIn('reviewed_source',path.read_text())
            (out/'next.jsonl').write_text('')
            with self.assertRaises(ValueError):
                trial.summary(out)

    def test_magnitudes(self):
        from quality.search23 import wider
        for i,task in enumerate(c.TASKS):
            rows=wider.inputs(task[0])
            self.assertEqual(len(rows),115)
            self.assertEqual(len(set(tuple(args[0]) for args,_ in rows)),115)
            self.assertIn([1,2],[a[0] for a,_ in rows])
            for (xs,),expected in rows:
                self.assertNotIn(xs,c.SEARCH_LISTS+c.PUBLIC_LISTS+c.HELD_LISTS)
                self.assertEqual(expected,measurements(xs)[i])

    def test_replay(self):
        import json
        from quality.search23 import wider
        path=Path(__file__).resolve().parents[2]/'results/2026-12-13/lab-23/search'
        self.assertEqual(trial.summary(path),json.loads((path/'summary.json').read_text()))
        self.assertEqual(wider.replay(path),json.loads((path/'wider_summary.json').read_text()))
