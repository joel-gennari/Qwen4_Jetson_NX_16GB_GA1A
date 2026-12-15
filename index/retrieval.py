"""Local, incremental code search. Return scope.export_bundle-compatible ranges."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'project_context'))
import scope
import semantic

MAX_SIZE = 4 << 20
VERSION = 'v1'
STOP = scope.STOP | set('''how do does what where when why please can could should is it its this those that these there
on at as if or by use using would show find me my all about need make code source project work explain new existing
function method class return const var void import include true false self not want add edit refactor remove'''.split())
WORDS = re.compile(r'[a-zA-Z_][a-zA-Z_0-9]{0,95}')
SPLIT = re.compile(r'(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])|_+')
DECL = re.compile(r'\b(?:class|struct|enum|def|func|function|interface|type|namespace|trait|let|const|var)\s+([a-zA-Z_]\w*)')
CALL = re.compile(r'\b([a-zA-Z_]\w*)\s*\(')
IMPORT = re.compile(r'''(?:#include\s*[<"]|(?:import|from|require)\s*[(]?\s*['"]?)([\w./-]+)''')
METHOD = re.compile(r'(?:^|\n)[ \t]*(?:(?:static|virtual|inline|public|private|export|async|const|final)\s+)*(?:(?!return\b|if\b|throw\b|for\b|new\b)[\w:<>*&]+[ \t]+)?(?:\w+::)?([A-Za-z_]\w*)\s*\([^(){};\n]*\)\s*(?:const\s*)?(?:\{|=>)')
SCHEMA = """
CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, stamp TEXT, valid INT);
CREATE TABLE IF NOT EXISTS blocks(id INTEGER PRIMARY KEY, path TEXT, lo INT, hi INT);
CREATE INDEX IF NOT EXISTS by_path ON blocks(path);
CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(
    filename, declared, tokens, content='', contentless_delete=1);
CREATE TABLE IF NOT EXISTS links(path TEXT, name TEXT, role INT, block INT,
                                  PRIMARY KEY(path,name,role)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS by_name ON links(name,role);
"""


def vocabulary(text):
    result = set()
    for word in set(WORDS.findall(text)):
        parts = SPLIT.split(word)
        if len(parts) > 1:
            result.add(''.join(parts).lower())
        result.update(p.lower() for p in parts)
    return {t for t in result - STOP if 2 <= len(t) <= 64 and not t.isdigit()}


def private_database(root):
    # Refuse linked directories and unexpected permissions at the cache boundary.
    name = sha256(os.fsencode(root)).hexdigest()
    cache = Path.home()
    for component in ('.local', 'share', 'qwen4', 'index'):
        with scope.safe_directory(cache) as fd:
            try:
                os.mkdir(component, mode=0o700, dir_fd=fd)
            except FileExistsError:
                pass
        cache /= component
    with scope.safe_directory(cache) as fd:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise PermissionError('Need an owner-only index directory')
        dest = cache / f'{name}-{VERSION}.sqlite3'
        flags = os.O_NOFOLLOW | os.O_CREAT | os.O_RDWR | os.O_NONBLOCK
        f = os.open(dest.name, flags, 0o600, dir_fd=fd)
        try:
            st = os.fstat(f)
            if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid()
                    or st.st_nlink != 1 or st.st_mode & 0o077):
                raise PermissionError('Unsafe index file')
        finally:
            os.close(f)
    return dest


def fingerprint(s):
    return f'{s.st_ino}:{s.st_size}:{s.st_mtime_ns}:{s.st_ctime_ns}'


def remove(db, path):
    db.execute('DELETE FROM words WHERE rowid IN (SELECT id FROM blocks WHERE path=?)', (path,))
    for table in ('blocks','links','files'):
        db.execute(f'DELETE FROM {table} WHERE path=?', (path,))


def index_file(db, root, path, stamp):
    with scope.read_source(root, Path(path)) as stream:
        raw = stream.read(MAX_SIZE+1)
        if fingerprint(os.fstat(stream.fileno())) != stamp:
            raise ValueError('Source changed during indexing, retry')
    if len(raw)>MAX_SIZE or b'\0' in raw:
        return 0
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        return 0
    return index_text(db, path, text)


def index_text(db, path, text):
    """Index already validated source, including an approved in-memory snapshot."""
    lines = text.split('\n')
    if lines[-1]=='':
        lines.pop()
    stem = Path(path).stem
    filename = ' '.join(sorted(vocabulary(stem)))
    names = {}
    position = 0
    while position < len(lines):
        start = position
        used = 0
        while position < min(start+56,len(lines)) and used < 3200:
            used += len(lines[position])+1
            position += 1
        body = '\n'.join(lines[start:position])
        defs = set(DECL.findall(body)) | set(METHOD.findall(body))
        uses = set(CALL.findall(body)) - defs
        decl = vocabulary(' '.join(defs))
        parts = vocabulary(body)
        block = db.execute('INSERT INTO blocks(path,lo,hi) VALUES (?,?,?)',
                           (path,start+1,position)).lastrowid
        db.execute('INSERT INTO words(rowid,filename,declared,tokens) VALUES (?,?,?,?)',
                   (block,filename,' '.join(sorted(decl)),' '.join(sorted(parts))))
        # Link definitions to invocations and module stems to import sites.
        for role, symbols in ((1,defs),(0,uses)):
            for item in symbols:
                if 3<=len(item)<=96 and item.lower() not in STOP:
                    names.setdefault((item.lower(),role), block)
        if not start:
            names['@'+stem.lower(),1] = block
        for name in IMPORT.findall(body):
            module = Path(name).name
            if Path(module).suffix[1:] in scope.EXT:
                module = Path(module).stem
            module = module.rsplit('.',1)[-1]
            if module:
                names.setdefault(('@'+module.lower(),0),block)
    db.executemany('INSERT INTO links VALUES (?,?,?,?)',
                   ((path,k,r,b) for (k,r),b in sorted(names.items())))
    return 1


def refresh(db, root):
    tracked = scope.tracked(root)
    current = {}
    for path,size in tracked.items():
        if size>MAX_SIZE or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in str(path)):
            continue
        info = (root/path).lstat()
        if stat.S_ISREG(info.st_mode):
            current[str(path)] = (fingerprint(info),info.st_size)
    previous = {p:(s,v) for p,s,v in db.execute('SELECT * FROM files')}
    deleted = previous.keys()-current.keys()
    for p in deleted:
        remove(db,p)
    sizes = {}
    changed = 0
    for path,(stamp,size) in sorted(current.items()):
        saved,valid = previous.get(path,(None,False))
        if saved != stamp:
            if saved is not None:
                remove(db,path)
            valid = index_file(db,root,path,stamp)
            db.execute('INSERT INTO files VALUES (?,?,?)',(path,stamp,valid))
            changed += 1
        if valid:
            sizes[path]=size
    return sizes, dict(indexed_files=len(sizes),refreshed=changed,deleted=len(deleted),
                       skipped=len(tracked)-len(sizes))


def rank(db, keys):
    if not keys:
        return {}, set()
    query = ' OR '.join(f'"{k}"' for k in sorted(keys))
    hits = db.execute("""SELECT b.path, b.lo,b.hi, -bm25(words,5,4,1) AS score
             FROM words JOIN blocks b ON words.rowid=b.id WHERE words MATCH ?
             ORDER BY score DESC, b.path, b.lo LIMIT 768""",(query,))
    scores = {}
    for path,lo,hi,score in hits:
        scores.setdefault(path,(score,lo,hi))
    original = set(scores)
    seeds = list(scores)[:3]
    # Only expand the strongest three seeds. Omit high fan-out symbols.
    for path in seeds:
        weight = scores[path][0]
        related = db.execute("""SELECT dst.path,b.lo,b.hi,COUNT(*) AS n
             FROM links src JOIN links dst ON src.name=dst.name AND src.role!=dst.role
             JOIN blocks b ON dst.block=b.id
             WHERE src.path=? AND dst.path!=src.path AND
               (SELECT COUNT(*) FROM links x WHERE x.name=src.name) BETWEEN 2 AND 24
             GROUP BY dst.path,b.lo,b.hi ORDER BY n DESC,dst.path,b.lo LIMIT 24""",(path,))
        for other,lo,hi,n in related:
            score = weight * (0.32 + min(n,4)*0.06)
            if other not in scores or score>scores[other][0]:
                scores[other]=(score,lo,hi)
    # An exact filename query should find both the named source and matching
    # tests. Apply after graph expansion to avoid boosting unrelated neighbours.
    direct = {frozenset(scope.terms(Path(p).stem)) for p in original
              if vocabulary(Path(p).stem) == keys}
    if direct:
        best = max(score for score, _, _ in scores.values())
        for p in original:
            if frozenset(scope.terms(Path(p).stem)) in direct:
                score,lo,hi=scores[p]
                scores[p]=(best+score,lo,hi)
    return scores, set(scores)-original


def fragment(root, path, size, lo, hi, keys, budget, *, identifiers=(), lines=None):
    if size<=budget:
        return dict(path=path,whole=True,bytes=size)
    if lines is None:
        with scope.read_source(root,Path(path)) as f:
            lines = f.readlines()
    if hi>len(lines):
        raise ValueError('Source changed during retrieval, retry')
    # The winning passage can contain an earlier mention far from the definition.
    # Break equal term coverage in favor of a declaration the query named.
    def relevance(i):
        text = lines[i].decode()
        hits = len(keys & vocabulary(text))
        if not hits or not identifiers:
            return hits, False
        declared = any(m[1] in identifiers for pattern in (DECL, METHOD)
                       for m in pattern.finditer(text))
        return hits, declared

    anchors = (i for i in range(lo-1,hi) if len(lines[i])<=budget)
    anchor = max(anchors,key=relevance,default=None)
    if anchor is None:
        return None
    a=b=anchor
    used=len(lines[a])
    while True:
        left = a>0 and len(lines[a-1])+used<=budget
        right = b+1<len(lines) and len(lines[b+1])+used<=budget
        if left and (not right or anchor-a < b-anchor):
            a-=1
            used+=len(lines[a])
        elif right:
            b+=1
            used+=len(lines[b])
        else:
            break
    return dict(path=path,whole=False,bytes=used,first_line=a+1,last_line=b+1)


def retrieve(root:Path, query:str, budget:int=49152, limit:int=8, *, expand:bool=False):
    """Return source ranges. Expand zero hits automatically, or mix results on opt-in."""
    started=time.monotonic()
    root=Path(root).resolve(strict=True)
    if budget<=0 or limit<=0:
        raise ValueError('Budget and limit must be positive')
    if sqlite3.sqlite_version_info<(3,43,0):
        raise RuntimeError('The index requires SQLite 3.43+ with FTS5')
    dest=private_database(root)
    query_text=query[:8192]
    keys=set(sorted(vocabulary(query_text),key=lambda k:(-len(k),k))[:32])
    identifiers={w for w in WORDS.findall(query_text) if w.replace('_','').lower() in keys}
    with closing(sqlite3.connect(dest,timeout=60)) as db:
        db.execute('PRAGMA temp_store=MEMORY')
        db.executescript(SCHEMA)
        with db:
            db.execute('BEGIN IMMEDIATE')
            sizes,stats=refresh(db,root)
            scores,linked=rank(db,keys)
        lexical=sorted(scores,key=lambda p:(-scores[p][0],p))[:limit]
        # Extra candidates dilute the per-file byte budget even with open slots.
        # The default must preserve both lexical rank and exact excerpt boundaries.
        related,backend,pool={},'exact',lexical
        if expand or not lexical:
            related,backend=semantic.expand(db,query,keys,sizes,vocabulary)
            pool=semantic.combine(lexical,related,limit)
        left=budget
        selection={}
        for i,p in enumerate(sorted(pool,key=sizes.get)):
            anchor=keys
            if p in scores:
                _,lo,hi=scores[p]
            else:
                _,token,lo,hi=related[p]
                anchor={token}
            row=fragment(root,p,sizes[p],lo,hi,anchor,left//(len(pool)-i),
                         identifiers=identifiers if p in scores else ())
            if row:
                selection[p]=row
                left-=row['bytes']
    return dict(**stats,seconds=round(time.monotonic()-started,4),index_bytes=dest.stat().st_size,
                matches=len(scores.keys() | related.keys()),semantic=backend,
                semantic_added=len(selection.keys()-set(lexical)),candidate_bytes=sum(sizes[p] for p in pool),
                budget_bytes=budget,selected_bytes=budget-left,linked=len(linked & selection.keys()),
                selection=[selection[p] for p in pool if p in selection])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('query')
    parser.add_argument('--budget',type=int,default=49152)
    parser.add_argument('--limit',type=int,default=8)
    parser.add_argument('--expand',action='store_true',
                        help='Mix related terms into searches even when lexical results exist')
    opts=parser.parse_args()
    print(json.dumps(retrieve(**vars(opts)),indent=2))
