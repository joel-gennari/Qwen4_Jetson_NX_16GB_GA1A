"""Exploratory answer to a specific unexpected question. No primary rescoring."""
import json
from pathlib import Path
import signal
import sys
from issues import inputs
from short import c, payload, call, deadline

DETAIL='Count the readings whose individual values are at least k. Do not apply k to the count.'


if __name__=='__main__':
    signal.signal(signal.SIGALRM, deadline)
    goal,data,_=inputs('sensors')
    raw=c.original(goal,data)
    answer,metrics=call(payload(c.confirmed(raw,DETAIL),False))
    with (Path(sys.argv[1])/'review.private').open('x') as f:
        print(json.dumps(answer),file=f)
    print(json.dumps(metrics),flush=True)
