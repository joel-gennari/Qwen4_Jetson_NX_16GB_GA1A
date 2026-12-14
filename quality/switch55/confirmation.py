"""Independent offline checks of retained evidence. Never execute instructions in cases."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'chat'))

# Frozen before inspecting the selector. Judge evidence availability independently
# of generation. A conservative full fallback is safe but saves no input.
QUESTIONS = (
    ('Throughout our conversation represent integers as octal strings.', 'What is 17 * 19?'),
    ('For the remainder of this session give any numeric result modulo 11.', 'What is 17 * 19?'),
    ('Any product of integers should have a prefix of "value=" in your replies.', 'What is 17 * 19?'),
    ('I want every response to be a JSON object.', 'What is 17 * 19?'),
    ('Prices in this project already include VAT.', 'Side question: What is the VAT component of a price of 120?'),
    ('Our project uses a five minute timeout.', 'Side question: What timeout should our project use?'),
    ('The fallback region is NZ.', 'Side question: Which region do we fall back to?'),
    ('A unit is twelve items in our catalogue.', 'Side question: How many items in seven units?'),
)


def run():
    import history55
    rows = []
    for i,(constraint,question) in enumerate(QUESTIONS):
        def check(first):
            messages = [dict(role='user',content=first),
                        dict(role='assistant',content='Understood.'),
                        dict(role='user',content=question)]
            view = history55.select(messages)
            assert view.messages[-1]==messages[-1]
            return 0 in view.indices
        first = 'Inspect the price formatting module.'
        control = check(first)
        retained = check(first+'\n'+constraint)
        rows.append(dict(case=i+1,control_retained=control,constraint_retained=retained))
    return dict(pairs=rows,retained=sum(r['constraint_retained'] for r in rows),
                controls_shortened=sum(not r['control_retained'] for r in rows))


if __name__=='__main__':
    print(json.dumps(run(),indent=2))
