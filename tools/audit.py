"""Local release check. Print file and category only, never the matched text."""
from pathlib import Path
import argparse
import hashlib
import ipaddress
import os
import re
import subprocess as sp
import sys

ROOT=Path(__file__).resolve().parents[1]
MANIFEST='snapshots/2026-12-12-boost/results.sha256'
BLOCKED=re.compile(r'(^|/)(\.env(?:\..*)?|\.ssh|\.git|private|logs|__pycache__|node_modules|projects\.json|control-socket|vocab\.json)(/|$)|\.(pem|key|p12|sqlite\w*|gguf|zip|log|tar|gz|pyc|so|dylib|pt|safetensors)$',re.I)
RULES={
    'personal path':r'/(?:Users|home|Volumes|var/folders|mnt)/[^\s/]+|[A-Za-z]:\\Users\\',
    'credential-like string':r'-----BEGIN (?:[A-Z ]+)?PRIVATE KEY-----|\b(?:AKIA[A-Z0-9]{16}|gh[pousr]_[a-zA-Z0-9]{20,}|hf_[a-zA-Z0-9]{20,}|sk-(?:proj-)?[a-zA-Z0-9_-]{20,}|github_pat_[a-zA-Z0-9_]{25,}|xox[baprs]-[\w-]{12,})',
    'embedded credential':r'(?i)https?://[^/\s:@]+:[^/\s@]+@|(?:api[_-]?key|password|access_token|secret_key)\s*[:=]\s*["\x27]?[\w+/-]{12,}|bearer\s+[\w.-]{16,}|[?&](?:signature|x-amz-signature|access_token)=[^&\s]{6,}',
    'SSH key':r'\bssh-(?:ed25519|rsa)\s+[A-Za-z0-9+/]{20,}',
    'MAC address':r'(?i)\b(?:[a-f0-9]{2}:){5}[a-f0-9]{2}\b',
}
EMAIL=re.compile(r'[A-Za-z0-9_.+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}')
IP=re.compile(r'(?<![\d.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![\d.])')
def findings(path,raw):
    if BLOCKED.search(path): yield 'local-only path'
    try: text=raw.decode('utf8')
    except UnicodeDecodeError:
        yield 'binary'
        return
    if '\0' in text: yield 'binary'
    text=path+'\n'+text
    for label,rule in RULES.items():
        if re.search(rule,text): yield label
    if any(not x.endswith(('.invalid','@example.org','@example.com')) for x in EMAIL.findall(text)):
        yield 'email'
    for token in set(IP.findall(text)):
        try: addr=ipaddress.ip_address(token)
        except ValueError: continue
        if addr.is_loopback or addr.is_unspecified: continue
        if path=='memory/test_suggestions.py' and token=='.'.join(('192','168','0','1')): continue
        if addr.is_private or addr.is_link_local: yield 'network address'
    # Optional local names stay outside the repository.
    private=Path.home()/'.config/qwen4/exclude-terms'
    if private.exists():
        haystack=text.casefold()
        if any(s.strip().casefold() in haystack for s in private.read_text().splitlines() if s.strip()):
            yield 'local exclusion'

def objects(listing, seen):
    with sp.Popen(['git','cat-file','--batch'],stdin=sp.PIPE,stdout=sp.PIPE,cwd=ROOT) as git:
        for record in listing.split(b'\0'):
            if not record: continue
            meta,name=record.split(b'\t',1)
            mode,oid,stage=meta.split()
            if mode not in (b'100644',b'100755') or stage!=b'0':
                raise ValueError('Link, submodule or unresolved path')
            if (name,oid) in seen:
                continue
            seen.add((name,oid))
            git.stdin.write(oid+b'\n')
            git.stdin.flush()
            actual,kind,size=git.stdout.readline().split()
            if actual!=oid or kind!=b'blob' or int(size)>12*1024*1024:
                raise ValueError('Unexpected object')
            raw=git.stdout.read(int(size))
            if git.stdout.read(1)!=b'\n': raise ValueError('Incomplete object')
            yield name.decode(),raw
        git.stdin.close()


def staged():
    listing=sp.check_output(['git','ls-files','--stage','-z'],cwd=ROOT)
    return dict(objects(listing,set()))


def history():
    """Scan just the commits reachable from the branch being shared, including deletions."""
    commits=sp.check_output(['git','rev-list','HEAD'],cwd=ROOT).decode().splitlines()
    seen=set()
    for commit in commits:
        raw=sp.check_output(['git','cat-file','commit',commit],cwd=ROOT)
        label='commit '+commit[:10]
        yield label,raw
        listing=sp.check_output(['git','ls-tree','-rz','--full-tree',
            '--format=%(objectmode) %(objectname) 0%x09%(path)',commit],cwd=ROOT)
        yield from objects(listing,seen)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--history',action='store_true',help='Also inspect all ancestors of HEAD')
    args=parser.parse_args()
    files=staged()
    errors=[(p,kind) for p,raw in files.items() for kind in set(findings(p,raw))]
    if args.history:
        count=0
        for p,raw in history():
            count+=1
            errors.extend((p,kind) for kind in set(findings(p,raw)))
        print(f'Checked {count} historical file versions and commit records.')
    for p,kind in errors: print(p,kind)
    lines=files[MANIFEST].decode().splitlines()
    for line in lines:
        digest,path=line.split('  ',1)
        if path not in files or hashlib.sha256(files[path]).hexdigest()!=digest:
            errors.append((path,'changed evidence'))
            print('Missing or changed evidence',path)
    print(f'Checked {len(files)} staged files and {len(lines)} evidence hashes. Findings {len(errors)}.')
    return bool(errors)

if __name__=='__main__': sys.exit(main())
