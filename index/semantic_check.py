"""Inspect aggregate coverage on user-selected repositories. Keep paths private."""
import json
import os
from pathlib import Path
from statistics import median
import sys
from unittest.mock import patch

from retrieval import retrieve, vocabulary

# Generic concepts chosen for each project. The expected token matches a filename,
# not a manually verified implementation. No file content or real filename is logged.
QUESTIONS = [
    [
        ('Where are delivery charges calculated?', 'shipping'),
        ('How do we manage merchandise in the warehouse?', 'inventory'),
        ('Where does the buyer enter their address?', 'customer'),
        ('How do we reimburse a dissatisfied shopper?', 'refund'),
        ('Where are vendor details stored?', 'supplier'),
        ('How do we collect money from buyers?', 'payment'),
        ('Where do purchased goods go before checkout?', 'cart'),
        ('How are bills generated for the buyer?', 'invoice'),
    ],
    [
        ('What happens when the hero loses vitality?', 'health'),
        ('Where is the viewpoint controlled?', 'camera'),
        ('How are enemies placed on the map?', 'spawn'),
        ('Where are foes defined?', 'enemy'),
        ('What handles fights and attacks?', 'combat'),
        ('Where do we handle keyboard buttons?', 'input'),
        ('How do we calculate leaderboard points?', 'score'),
        ('Where is the surrounding landscape drawn?', 'terrain'),
    ],
    [
        ('How do we play sound effects?', 'audio'),
        ('Where is the background soundtrack handled?', 'music'),
        ('How do we award points?', 'score'),
        ('Where do characters receive injuries?', 'damage'),
        ('Where is the fighting system?', 'combat'),
        ('How does an agent follow a route?', 'path'),
        ('How is the landscape generated?', 'terrain'),
    ],
]


def evaluate(root, questions):
    root=Path(root).resolve(strict=True)
    hits=[]
    for query,target in questions:
        assert target not in vocabulary(query)
        trial=[]
        for flag in ['0','1']:
            with patch.dict(os.environ,QWEN4_SEMANTIC=flag):
                result=retrieve(root,query,10000,4,expand=flag=='1')
            assert result['selected_bytes']<=10000
            found=any(target in vocabulary(Path(x['path']).stem) for x in result['selection'])
            trial.append((found,result['seconds'],result['semantic']))
        hits.append(trial)
    print(json.dumps(dict(n=len(hits),lexical=sum(a[0] for a,b in hits),
        combined=sum(b[0] for a,b in hits),gained=sum(b[0] and not a[0] for a,b in hits),
        lost=sum(a[0] and not b[0] for a,b in hits),local=sum(b[2]=='local' for a,b in hits),
        glossary=sum(b[2]=='glossary' for a,b in hits),
        lexical_s=round(median(a[1] for a,b in hits),4),combined_s=round(median(b[1] for a,b in hits),4))),flush=True)


if __name__=='__main__':
    if len(sys.argv)!=4:
        raise SystemExit('Provide inventory, first and second game Git roots in that order.')
    for root,questions in zip(sys.argv[1:],QUESTIONS):
        evaluate(root,questions)
