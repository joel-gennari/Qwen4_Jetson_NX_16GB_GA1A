"""Package only the reviewed game. Keep the offline file independent of the repo."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import sys


GAME = Path(__file__).resolve().parents[2]/'examples'/'arcfall'
SCRIPTS = ('level', 'rules', 'ray', 'motion', 'target', 'swarm', 'pulse', 'keys', 'render', 'game')


def pack():
    page = (GAME/'index.html').read_text()
    css = (GAME/'style.css').read_text()
    scripts = []
    for name in SCRIPTS:
        text = (GAME/(name+'.js')).read_text()
        tag = f'<script src="{name}.js" defer></script>'
        if '</script' in text.lower() or page.count(tag) != 1:
            raise ValueError('Review the script list')
        page = page.replace(tag, f'<script>{text}</script>')
        scripts.append(text)

    def policy(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    page = page.replace('<link rel="stylesheet" href="style.css">', f'<style>{css}</style>')
    return page.replace("script-src 'self'", 'script-src '+' '.join(map(policy, scripts))).replace(
        "style-src 'self'", 'style-src '+policy(css))


if __name__ == '__main__':
    with Path(sys.argv[1]).open('x', encoding='utf-8') as out:
        out.write(pack())
