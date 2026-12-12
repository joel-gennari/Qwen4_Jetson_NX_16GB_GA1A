"""Check the development-only client offline, isolated from historical imports."""
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class MoreEdits(unittest.TestCase):
    def test_fresh_client(self):
        from quality.edits_more.prepare import prepare
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/'comparison'
            prepare(dest)
            with self.assertRaises(FileExistsError):
                prepare(dest)
            subprocess.run([sys.executable, '-I', '-B', __file__, '--staged'], check=True, cwd=dest)


if __name__ == '__main__':
    if sys.argv[1:] != ['--staged']:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        unittest.main()
    sys.path.insert(0, str(Path.cwd()))
    from effort import edit_trial
    from edits import DEV, HELDOUT, grade, originals, prompts

    assert not HELDOUT
    assert len(DEV) == 6
    assert sum(len(edit.witnesses) for edit in DEV.values()) == 24
    for language in ('py', 'cpp', 'js'):
        assert sum(task.startswith(language + '_') for task in DEV) == 2
    first = list(edit_trial.schedule('dev', 'effort'))
    reverse = list(edit_trial.schedule('dev', 'effort', reverse=True))
    assert reverse == [first[i ^ 1] for i in range(12)]
    for i, (task, text) in enumerate(prompts().items()):
        edit = DEV[task]
        before = originals(edit)
        assert list(before) == list('ABC'[:len(edit.replacements)])
        assert first[i * 2][0:2] == (task, text)
        assert [r[2] for r in first[2*i:2*i+2]] == (['low', 'high'] if i % 2 else ['high', 'low'])
        for lines in itertools.product(*edit.replacements):
            assert all(line not in text for line in lines)
            reply = json.dumps(dict(zip(before, lines, strict=True)))
            result = grade(task, reply)
            assert result['matched'] and result['passed'] == len(edit.witnesses)
            assert result['changed_lines'] == len(before)
            assert grade(task, reply, 'length')['unscored'] == len(edit.witnesses)
        assert grade(task, json.dumps(before))['failed'] > 0
        assert not grade(task, '{}')['valid']
        unknown = json.dumps(dict(before, A='review this'))
        assert grade(task, unknown)['review']
