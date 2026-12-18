"""Freeze two disposable project edit sequences and compare exact resulting text."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

from ga1a_os import ista_harness, project
from ga1a_os.workspace import Workspace
from quality.ista110.report import require


def fixtures():
    plans = [
        ('parcel.py', 234, 'def fee(items):\n    return items * 4 + 1\n',
         [('Change the per-item fee in parcel.py to 7. Leave the fixed amount unchanged.',
           '    return items * 7 + 1'),
          ('Change the fixed amount in parcel.py to 3. Keep the current per-item rate.',
           '    return items * 7 + 3')]),
        ('limits.py', 268, 'def allowed(count):\n    return count < 14\n',
         [('Fix limits.py so the count can equal the limit. Use <= and keep the same limit.',
           '    return count <= 14'),
          ('Update the limit in limits.py to 20. Keep the current comparison operator.',
           '    return count <= 20')])
    ]
    frames = {}
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        ws = Workspace(root)
        for i, (name, n, fn, edits) in enumerate(plans):
            text = ''.join(f'option_{j:05d} = {j+100}\n' for j in range(n))+'\n'+fn
            history = []
            for turn, (question, replacement) in enumerate(edits):
                (root/name).write_text(text)
                parts = project.gather(ws, ws.files(), question)
                require(len(parts) == 1 and parts[0].text.rstrip() == text.rstrip(), 'Check excerpt')
                revised = text[:text.rfind('\n', 0, -1)+1]+replacement+'\n'
                guide = ista_harness.ista_guidance(question)
                for arm in 'AB':
                    prompt = project.prompt_for(question, parts, history, True, files_first=arm=='B')
                    frames[f'{i}{arm}{turn}'] = ((guide+'\n\n' if guide else '')+prompt, parts, revised)
                history.append((question, 'User approved a change to '+name+'. Read the updated file for new work.'))
                text = revised
    return {key:frames[key] for key in ('0A0','0A1','0B0','0B1','1B0','1B1','1A0','1A1')}


def assess(root):
    rows = list(map(json.loads,(root/'projects.jsonl').read_text().splitlines()))
    result = []
    for row, (label, (_,parts,expected)) in zip(rows, fixtures().items(), strict=True):
        answer = (root/(label+'.private')).read_text()
        require(row['frame'] == label and sha256(answer.encode()).hexdigest() == row['sha256'],
                'Mismatched answer')
        try:
            _, revised = project.parse_patch(answer, parts)
            match = revised == expected
        except ValueError:
            match = False
        result.append(dict(row, exact=match))
    return result


if __name__ == '__main__':
    print(json.dumps(assess(Path(sys.argv[1])),indent=2))
