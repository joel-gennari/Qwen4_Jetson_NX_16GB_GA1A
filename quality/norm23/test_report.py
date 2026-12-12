"""Guard the denominator, token counts and bank rotations independently of CUDA."""
import unittest
from quality.norm23 import weights, trial, report, cases


class Comparison(unittest.TestCase):
    def trace(self):
        rows,lines=[],[]
        for mode in trial.MODES:
            rows.append(dict(mode=mode,tokens=1,prompt_tokens=2))
            lines.extend(['begin 2','step 0'])
            k=int(mode.rstrip('a'))
            denom=8 if mode.endswith('a') else k
            width=max(k,denom)
            for layer in range(40):
                n=1 if layer==39 else 2
                lines.append(f'raw {layer} {width}'+(' 0.01'*width)*n)
                lines.append(f'norm {layer} {k}'+(f' {1/denom}'*k)*n)
        return rows,lines

    def test_reduction_and_expansion(self):
        rows,lines=self.trace()
        result=weights.check(rows,lines)
        self.assertEqual([r['mean_sum'] for r in result['modes'].values()],[1,1,2,1,.5])
        self.assertEqual(result['modes']['4a']['rows'],79)
        lines[-1]=lines[-1].replace('0.125','0.25')
        with self.assertRaises(ValueError):
            weights.check(rows,lines)

    def test_summary(self):
        jobs=trial.prompts('test')['code']
        rows=[]
        for i,mode in trial.schedule(len(jobs),trial.MODES[:3]):
            passed=(mode=='16a' or i!=0)
            rows.append(dict(index=i,mode=mode,prompt_sha256=trial.digest(jobs[i]),tokens=1,
                             wall_s=1,grade_s=0,cutoff=not passed,name=cases.TEST[i][0],
                             status='pass' if passed else 'cutoff',checks=['pass']*12 if passed else []))
        data=dict(stage='test',code=rows)
        result=report.summary(data)
        self.assertEqual(result['16a']['gained'],[cases.TEST[0][0]])
        self.assertEqual(result['8']['solved'],11)
        rows[0],rows[1]=rows[1],rows[0]
        with self.assertRaises(ValueError):
            report.summary(data)

    def test_verified_trials(self):
        from pathlib import Path
        import json
        base=Path(__file__).resolve().parents[2]/'results/2026-12-13/lab-23'
        for stage in ('dev','test'):
            data=json.loads((base/(stage+'.json')).read_text())
            saved=json.loads((base/(stage+'_summary.json')).read_text())
            self.assertEqual(report.summary(data),saved)
            data['code'][0]['prompt_sha256']=''
            with self.assertRaises(ValueError):
                report.summary(data)

    def test_replay_rejects_changed_reasoning(self):
        from pathlib import Path
        import json
        from quality.norm23 import reason_report as check
        path=Path(__file__).resolve().parents[2]/'results/2026-12-13/lab-23'
        rows=check.p.read(path/'reason.jsonl')
        controls=check.p.read(path/'search/next.jsonl')[-3:]
        self.assertEqual(check.summary(rows,controls),json.loads((path/'reason_summary.json').read_text()))
        rows[1]['rows'][0]['observed']=False
        with self.assertRaises(ValueError):
            check.summary(rows,controls)

    def test_all_corrections_have_matching_controls(self):
        from pathlib import Path
        import json
        from quality.norm23 import direct
        path=Path(__file__).resolve().parents[2]/'results/2026-12-13/lab-23'
        data=json.loads((path/'direct.json').read_text())
        self.assertEqual(direct.summary(data,path),json.loads((path/'direct_summary.json').read_text()))
        data['calls'][0]['prompt_tokens']+=1
        with self.assertRaises(ValueError):
            direct.summary(data,path)
