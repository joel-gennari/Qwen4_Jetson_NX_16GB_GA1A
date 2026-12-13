"""Paired post-hoc test on the four flagged cases, holding prompt structure fixed."""
import json
from original import CASES, Turn, post, grade, idle_checks, answer_check


def run():
    pair = 0
    for name,question,answer,context in CASES[16:]:
        finding = idle_checks.inspect_answer(question,answer,context)
        if not finding:
            continue
        results = dict(name=name)
        for mode in (('empty','card') if pair%2 else ('card','empty')):
            card = finding if mode=='card' else {}
            prompt = Turn('',0,question,answer,context,(),finding=card).repair_prompt()
            outcome = answer_check.review(prompt,answer,'stop',post,lambda:32768,short=True)
            label = grade(name,outcome.get('suggestion',answer))
            if outcome['status'] not in ('different','same'):
                label = 'incomplete'
            results[mode]=dict(grade=label,status=outcome['status'],seconds=outcome['elapsed'])
        print(json.dumps(results),flush=True)
        pair += 1


if __name__=='__main__':
    run()
