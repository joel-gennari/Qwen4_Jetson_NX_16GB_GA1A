"""Collect the two helper checks and the manually reviewed sensors replay separately."""
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

from quality.clarify31.report import BANK, cases, guard, grade, digest


def collect(root):
    report={}
    for name in ('pilot','followup','long'):
        work=root/name
        rows=[json.loads(s) for s in (work/'rows.jsonl').read_text().splitlines()]
        report[name]=dict(health=guard(work),rows=rows)
        if name=='followup':
            row,=rows
            answer=json.loads((work/'review.private').read_text())
            if digest(answer)!=row['answer_sha256'] or row['finish']!='stop' or row['cache_n']:
                raise ValueError('Check replay')
            with patch.object(grade,'BANK',BANK), patch.object(grade,'cases',cases), \
                 patch.object(grade,'METHODS',{'count','index'}):
                start=time.monotonic()
                row.update(grade.new_grade('sensors',answer,False))
                row['grade_s']=round(time.monotonic()-start,6)
    return report


if __name__=='__main__':
    print(json.dumps(collect(Path(sys.argv[1])),indent=2))
