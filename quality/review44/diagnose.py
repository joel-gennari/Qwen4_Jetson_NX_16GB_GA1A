"""Save only visible structured review outputs privately. Never capture reasoning."""
from pathlib import Path
import json
import sys
import time
from review_transport import Request
import model_review
from pilot import CASES

def main(root):
    for name,question,answer,signals in CASES[:2]:
        req = Request(8094)
        results = []
        started = time.monotonic()
        def infer(prompt):
            value = req.infer(prompt)
            results.append(value)
            (root/(name+'.private')).write_text(json.dumps(results))
            return value
        outcome = model_review.run([dict(role='user',content=question)],answer,signals,infer,req.cancelled)
        print(json.dumps(dict(name=name,state=outcome['state'],seconds=round(time.monotonic()-started,2),
                              calls=outcome['calls'])),flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]))
