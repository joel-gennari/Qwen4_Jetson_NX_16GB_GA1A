"""Bundle a private local viewer for the reviewed Round 38 answers only."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from quality.scene38.report import OUT, STAGES, digest, normalized, summary

SOURCE = Path(__file__).with_name('viewer')


def scene_data(private):
    run = json.loads((OUT/'run.json').read_text())
    timings = summary(run)
    answers = [json.loads(line) for line in private.read_text().splitlines()]
    if [digest(answer) for answer in answers] != [row['answer_sha256'] for row in run['rows']]:
        raise ValueError('The answers differ from the reviewed study')
    a, b, c, d = [normalized(answers[i], STAGES[i]) for i in range(4)]
    return dict(a=a+b, b=a+c, c=d,
                times=[['New light only', timings['light']['mean_s']], ['Full redraw', timings['restart']['mean_s']]],
                titles=dict(a=f'{len(a)} child parts · {len(b)} kite parts',
                            b=f'{len(a)} child parts reused · {len(c)} light parts',
                            c=f'{len(d)} parts generated from scratch'),
                descriptions=dict(
                    a='The first draft finished in 56 seconds. The simulated user changed the request at three minutes.',
                    b='The pose and the hand position were fixed before the choice. Only the lantern needed a new model call.',
                    c='A separate model call regenerated both the child and the lantern. Compare the character and grip with the Light view.'))


def bundle(private, install, output):
    data = scene_data(private)
    modules = install.resolve()/'node_modules'
    with tempfile.TemporaryDirectory(dir=modules.parent) as work:
        path = Path(work)
        (path/'data.json').write_text(json.dumps(data))
        (path/'main.js').write_bytes((SOURCE/'main.js').read_bytes())
        subprocess.run([modules/'.bin/esbuild', 'main.js', '--bundle', '--minify', '--outfile=app.js'],
                       cwd=path, check=True)
        script = (path/'app.js').read_text().replace('</script', '<\\/script')
    note = ('Mean request times after the change, three repeats of one scene. Both outputs needed syntax fixes. '
            'The viewer aligns the arms and kite string separately. Uncheck alignment to see the original geometry.')
    html = (SOURCE/'index.html').read_text().replace('__NOTE__', note).replace('__SCRIPT__', script)
    with output.open('x') as out:
        out.write(html+'\n<!--\n'+(modules/'three/LICENSE').read_text()+'-->\n')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit('Expected the private answer file, npm install directory and new HTML destination.')
    bundle(*map(Path,sys.argv[1:]))
