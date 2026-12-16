"""Mechanical, offline packaging of a reviewed build. No source transformations."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import re
import sys

GAME = Path(__file__).resolve().parents[2]/'examples'/'lunar-freight'
SCRIPTS = ('levels.js','rules.js','session.js','app.js')


def integrity(content):
    return "'sha256-"+b64encode(sha256(content.encode()).digest()).decode()+"'"


def pack():
    page=(GAME/'index.html').read_text()
    css=(GAME/'style.css').read_text()
    scripts=[(GAME/name).read_text() for name in SCRIPTS]
    if '</style' in css.lower() or any('</script' in s.lower() for s in scripts):
        raise ValueError('Unsupported inline content')
    policy="default-src 'none'; base-uri 'none'; form-action 'none'; style-src "+integrity(css)
    policy+='; script-src '+' '.join(map(integrity,scripts))
    meta='<meta http-equiv="Content-Security-Policy" content="'+policy+'">'
    page,n=re.subn(r'<head\b[^>]*>',lambda m:m[0]+meta,page,flags=re.I)
    if n!=1:
        raise ValueError('Missing head')
    page,n=re.subn(r'<link\b[^>]*href=["\'](?:\./)?style\.css["\'][^>]*>',
                   lambda m:'<style>'+css+'</style>',page,flags=re.I)
    if n!=1:
        raise ValueError('Unexpected stylesheet')
    for name in SCRIPTS:
        page,n=re.subn(r'<script\b[^>]*src=["\'](?:\./)?'+re.escape(name)+r'["\'][^>]*>\s*</script\s*>',
                       '',page,flags=re.I)
        if n!=1:
            raise ValueError('Unexpected scripts')
    tags='\n'.join('<script>'+s+'</script>' for s in scripts)
    page,n=re.subn('</body>',lambda m:tags+'\n'+m[0],page,flags=re.I)
    if n!=1:
        raise ValueError('Missing body')
    return page


if __name__=='__main__':
    with Path(sys.argv[1]).open('x',encoding='utf-8') as stream:
        stream.write(pack())
