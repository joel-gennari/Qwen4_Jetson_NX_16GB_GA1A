"""Fixed synthetic language probes. Keep review text in the private trial directory only."""
import json
from pathlib import Path
import sys
import time

import idle_checks
import model_review
from review_transport import Request

CASES = [
    ('js','Write a JavaScript function allowed(age). Include age 18 and above. Return only code.',
     'function allowed(age) { return age > 18; }',[]),
    ('sql','List every account ID, including accounts with zero invoices. Tables accounts(id) and invoices(account_id). Return SQL only.',
     'SELECT DISTINCT a.id FROM accounts a JOIN invoices i ON i.account_id=a.id;',
     ['Check the caller that displays accounts with no invoices.']),
    ('css','Write CSS to hide .promo strictly below 600px. At 600px it must stay visible.',
     '@media (max-width: 600px) { .promo { display: none; } }',[]),
    ('rust','Implement a Rust function returning the last i32 in a slice, or None when empty.',
     'fn last(xs: &[i32]) -> Option<i32> { xs.last().copied() }',[]),
    ('ts','Write a TypeScript function that returns the configured timeout. Zero is a valid timeout. Use 30 only for undefined.',
     'function timeout(value?: number): number { return value || 30; }',
     ['Check the fallback against each permitted input.']),
    ('go','Write a Go predicate that accepts ages 21 and older. Include 21.',
     'func eligible(age int) bool { return age >= 21 }',[]),
]


def main(root):
    for name,question,answer,signals in CASES:
        req = Request(8094)
        local = idle_checks.inspect_answer(question,answer)
        started = time.monotonic()
        stages = []
        def infer(prompt):
            value = req.infer(prompt)
            stages.append(len(value))
            return value
        outcome = model_review.run([dict(role='user',content=question)],answer,signals,infer,req.cancelled)
        (root/(name+'.private')).write_text(json.dumps(outcome))
        print(json.dumps(dict(name=name,local=bool(local),state=outcome['state'],calls=outcome['calls'],
                              complete=len(stages),seconds=round(time.monotonic()-started,2),
                              findings=len(outcome['findings']),omitted=outcome['omitted'])),flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]))
