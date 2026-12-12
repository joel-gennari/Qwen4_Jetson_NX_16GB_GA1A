"""Optional English word-vector expansion on this Mac. No network or downloads."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import math
import os
import re
import subprocess
import sys

HELPER = Path(__file__).with_name('neighbors.swift').resolve()
# Keep path, API and identifier searches on the fast, exact route.
CODE = re.compile(r'[/\\_`]|[a-z][A-Z]|\w\.[A-Za-z]|\w\(')
FILLER = set("""our they them their who into out changing used implement handle logic
                happens doing want works from which help right wrong issue being see
                user users when after before again anything other without more have get
                gets once also well much here give tell same each controls handles""".split())


# Small, editable vocabulary for common coding, commerce and game terms.
# A group only contributes terms already present in this checkout.
CONCEPTS = tuple(frozenset(line.split()) for line in """
access login signin authentication authorize session auth
account profile identity user
permission role privilege access authorize
delete erase destroy remove purge
backup restore recover snapshot recovery
persist persistence save serialize storage
import load ingest read
export download output write
queue schedule task job worker
message notification alert notice
preferences settings configuration options
report analytics dashboard statistics
search lookup filter query
keyboard button gamepad input controls
render display draw graphics
motion movement locomotion move walking
collision contact overlap intersection
speed acceleration velocity
landscape terrain ground elevation
opponent foe enemy adversary
fight fighting battle combat melee
damage wound injury hit hurt
health vitality hp
camera viewpoint perspective
music soundtrack song
audio sound sfx
score leaderboard points ranking
protagonist player hero avatar
spawn respawn generate
path navigation route pathfinding
merchant vendor supplier
buyer shopper client customer
parcel delivery shipment shipping freight postage
inventory warehouse stock merchandise
quantity count units amount
basket cart checkout
reimburse refund reimbursement
pay payment charge transaction
bill billing invoice
price cost pricing
product item goods sku
purchase order buying
sale discount promotion coupon
""".strip().splitlines())


def glossary(words,terms):
    available=set(terms)
    result=[]
    for key in words:
        stems={key}
        if key.endswith('s'):
            stems.add(key[:-1])
        if key.endswith('ies'):
            stems.add(key[:-3]+'y')
        if key.endswith('ing'):
            stems.update((key[:-3],key[:-3]+'e'))
        if key.endswith('ed'):
            stems.update((key[:-2],key[:-1]))
        matches=set()
        for group in CONCEPTS:
            if group & stems:
                matches.update(available & group)
        # Pseudo-distances put explicit aliases ahead of loose vector matches.
        result.append({k:0.65 if k in stems else 0.85 for k in sorted(matches)})
    return result


# One successful vector lookup in memory for Preview followed by Send.
# Never cache source ranges. Retrieval refreshes the checkout on every call.
_last=None

def clear_cache():
    global _last
    _last=None

def neighbors(query,terms):
    """Return a row per query token, or no rows if local support is unavailable."""
    global _last
    if sys.platform!='darwin' or not HELPER.is_file() or not Path('/usr/bin/xcrun').is_file():
        return []
    try:
        # Only the trusted helper path appears on the command line. Pass plain vocabulary
        # through pipes and work outside the checkout, including for untrusted projects.
        payload=json.dumps(dict(query=query,terms=terms))
        key=hashlib.sha256(payload.encode()).digest()
        prior=_last
        if prior and prior[0]==key:
            return json.loads(prior[1])
        result=subprocess.run(['/usr/bin/xcrun','swift',str(HELPER)],cwd='/',
            input=payload,text=True,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=5)
        rows=json.loads(result.stdout)
        allowed=set(terms)
        if len(rows)!=len(query) or not all(isinstance(row,dict) and row.keys()<=allowed for row in rows):
            return []
        clean=[{k:v for k,v in row.items() if math.isfinite(v) and 0<v<=1.16} for row in rows]
        if len(result.stdout)<=262144:
            _last=(key,json.dumps(clean))
        return clean
    except (OSError,subprocess.SubprocessError,ValueError,TypeError,OverflowError):
        return []


def expand(db,query,keys,files,vocabulary):
    """Score distinct matches within filenames, then rescue near declarations."""
    if os.getenv('QWEN4_SEMANTIC')=='0' or CODE.search(query) or len(query.split())<2:
        return {},'exact'
    words=sorted((k for k in keys-FILLER if k.isalpha() and len(k)>=4),
                 key=lambda k:(-len(k),k))[:6]
    if not words:
        return {},'exact'
    joined=''.join(query.lower().split())
    by_name=defaultdict(list)
    for path in files:
        tokens=vocabulary(Path(path).stem)
        if tokens==keys or joined in tokens:
            return {},'exact'
        for token in tokens:
            by_name[token].append(path)
    db.execute('CREATE VIRTUAL TABLE IF NOT EXISTS temp.terms USING fts5vocab(main,words,col)')
    terms=[r[0] for r in db.execute("""SELECT DISTINCT term FROM terms
        WHERE col IN ('filename','declared') AND length(term) BETWEEN 3 AND 20
        AND term NOT GLOB '*[^a-z]*' ORDER BY term LIMIT 50000""") if r[0] not in keys]
    if not terms:
        return {},'exact'
    rows=glossary(words,terms)
    backend='glossary'
    if not any(rows):
        rows=neighbors(words,terms)
        backend='local'
        if not rows:
            return {},'fallback'
    max_shared=min(64,max(8,len(files)//4))
    scores=defaultdict(float)
    best={}
    for row in rows:
        # Reward multiple related concepts in one file, without double-counting
        # repeated synonyms of the same query word.
        hits={}
        for token,d in sorted(row.items(),key=lambda x:(x[1],x[0])):
            if d>1.12:
                break
            if len(by_name.get(token,())) > max_shared:
                continue
            for path in by_name.get(token,()):
                value=(1.18-d)**2
                if value>hits.get(path,0):
                    hits[path]=value
                    if value>best.get(path,(0,))[0]:
                        best[path]=(value,token,1,1)
        for token,d in sorted(row.items(),key=lambda x:(x[1],x[0]))[:3]:
            if d>1.10 or token in by_name:
                continue
            blocks=db.execute("""SELECT path,lo,hi FROM blocks JOIN words
                ON words.rowid=blocks.id WHERE words MATCH ? ORDER BY path,lo LIMIT 65""",
                ('declared : "'+token+'"',)).fetchall()
            if len(blocks)>max_shared:
                continue
            for path,lo,hi in blocks:
                if path not in files:
                    continue
                value=0.5*(1.18-d)**2
                if value>hits.get(path,0):
                    hits[path]=value
                    if value>best.get(path,(0,))[0]:
                        best[path]=(value,token,lo,hi)
        for path,value in hits.items():
            scores[path]+=value
    return {path:(v,*best[path][1:]) for path,v in scores.items()},backend


def combine(lexical,related,limit):
    # Preserve the first half of lexical slots and fill gaps if there are few hits.
    keep=lexical[:(limit+1)//2]
    chosen=sorted((p for p in related if p not in keep),key=lambda p:(-related[p][0],p))
    mixed=keep+chosen[:limit-len(keep)]
    return (mixed+[p for p in lexical if p not in mixed])[:limit]
