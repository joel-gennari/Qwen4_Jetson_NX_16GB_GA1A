"""Exercise only synthetic directories with a temporary HOME."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import project_memory as memory


# Predeclared in RECALL.md. Both variants use identical text and prompt budgets.
NOTES = {
    'A': ('Cancel the timer before retry.', 'fix', 'Billing.retry'),
    'B': ('Reopen the socket before retry.', 'fix', 'Mail.retry'),
    'C': ('Check the generation after a timeout.', 'fix', 'jobs/queue.py'),
    'D': ('Use integer cents.', 'decision', None),
    'E': ('Close the file on overflow.', 'fix', None),
}
QUERIES = {
    'Why does Billing.retry() repeat?': 'AD',
    'Check Mail.retry on timeout.': 'BD',
    'Why is jobs/queue.py stuck?': 'CD',
    'Compare Billing.retry with Mail.retry.': 'ABD',
    'Investigate Logging.retry on timeout.': 'D',
    'Is Billing.retryLater related to overflow?': 'DE',
    'Show the timer in PreBilling.retry.': 'D',
    'Why does jobs/queue.pyx timeout?': 'D',
}


def compare_recall(root, scoped):
    for text, kind, scope in NOTES.values():
        if scoped and scope:
            memory.remember(root, text, kind, scope=scope)
        else:
            memory.remember(root, text, kind)
    relevant, irrelevant = set(), set()
    for query, expected in QUERIES.items():
        block = memory.recent(root, query, budget=3600)
        for key, (text, _, _) in NOTES.items():
            if text in block:
                (relevant if key in expected else irrelevant).add((query, key))
    return relevant, irrelevant


class ProjectMemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        env = patch.dict(os.environ, HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.store = self.home/'.local/share/qwen4/memory'
        self.a = self.home/'one'/'identical'
        self.b = self.home/'two'/'identical'
        self.a.mkdir(parents=True)
        self.b.mkdir(parents=True)

    def cli(self, *args, note='', check=True):
        return subprocess.run([sys.executable, '-B', memory.__file__, str(self.a), *args],
                              input=note, text=True, capture_output=True, check=check, timeout=10)

    def test_empty_reads_are_inert(self):
        self.assertEqual(memory.recent(self.a, 'inventory'), '')
        self.assertFalse(memory.forget(self.a, 'missing'))
        self.assertEqual(memory.clear(self.a), 0)
        self.assertFalse((self.home/'.local').exists())

    def test_private_storage_across_processes(self):
        result = self.cli('remember', note='Warehouse reserve is 12 units.')
        self.assertNotIn('reserve', result.stdout)
        notes = json.loads(self.cli('list').stdout)
        self.assertEqual(len(notes), 1)
        self.assertIn('12 units', self.cli('recall', 'warehouse').stdout)
        file, = self.store.iterdir()
        self.assertEqual(stat.S_IMODE(self.store.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)
        self.assertNotIn(str(self.a), file.read_text())
        self.assertEqual(list(self.a.iterdir()), [])
        self.assertFalse(self.cli('clear', check=False).returncode == 0)
        self.cli('forget', notes[0]['id'])
        self.assertEqual(json.loads(self.cli('list').stdout), [])
        self.assertEqual(list(self.store.iterdir()), [])

    def test_scope_and_replacement(self):
        memory.remember(self.a, 'Only first project')
        self.assertEqual(memory.recent(self.b, ''), '')
        alias = self.home/'alias'
        alias.symlink_to(self.a, target_is_directory=True)
        self.assertIn('Only first', memory.recent(alias, ''))
        self.a.rename(self.a.with_name('retired'))
        self.a.mkdir()
        self.assertEqual(memory.recent(self.a, ''), '')

    def test_deletion_is_scoped(self):
        memory.remember(self.a, 'Shared')
        memory.remember(self.a, 'Another')
        memory.remember(self.b, 'Shared')
        with self.assertRaises(ValueError):
            memory.forget(self.a, None)
        self.assertEqual(memory.clear(self.a), 2)
        self.assertEqual(memory.list_notes(self.a), [])
        self.assertEqual(memory.list_notes(self.b)[0]['text'], 'Shared')

    def test_rank_dedup_and_no_query_logging(self):
        memory.remember(self.a, 'StockLedger uses integer quantities')
        memory.remember(self.a, 'Reserve holds expire')
        memory.remember(self.a, 'Use currency codes')
        memory.remember(self.a, 'Reserve   holds expire\n')
        notes = memory.list_notes(self.a)
        self.assertEqual(len(notes), 3)
        self.assertEqual(notes[0]['text'], 'Reserve holds expire')
        result = memory.recent(self.a, 'stock_ledger QUERYSENTINEL')
        self.assertLess(result.index('StockLedger'), result.index('Reserve'))
        self.assertLess(result.index('Reserve'), result.index('currency'))
        self.assertNotIn('QUERYSENTINEL', next(self.store.iterdir()).read_text())

    def test_decision_ties_and_matching_fixes(self):
        self.cli('remember','--kind','decision',note='Prefer cents.')
        memory.remember(self.a,'Recent note')
        memory.remember(self.a,'Reset LeaseTimer before retry.','fix')
        text = memory.recent(self.a,'Unrelated')
        self.assertLess(text.index('Decision'),text.index('Recent'))
        self.assertNotIn('LeaseTimer',text)
        text = memory.recent(self.a,'lease_timer')
        self.assertLess(text.index('Verified fix'),text.index('Decision'))
        self.assertEqual(memory.recent(self.b,'lease_timer'),'')
        self.assertLessEqual(len(memory.recent(self.a,'lease_timer',150).encode()),150)
        memory.remember(self.a,'Recent note','decision')
        self.assertEqual(len(memory.list_notes(self.a)),3)
        self.assertEqual(memory.list_notes(self.a)[0]['kind'],'decision')
        with self.assertRaises(ValueError):
            memory.remember(self.a,'Bad','unknown')

    def test_scoped_comparison(self):
        old_hits, old_extra = compare_recall(self.a, False)
        hits, extra = compare_recall(self.b, True)
        self.assertEqual((len(old_hits), len(old_extra)), (13, 11))
        self.assertTrue(old_hits <= hits)
        self.assertEqual(len(hits), sum(map(len, QUERIES.values())))
        self.assertEqual(extra, set())

    def test_scope_refresh_rename_and_retirement(self):
        text = 'Discard stale results.'
        self.cli('remember', '--kind', 'fix', '--scope', 'jobs::load', note=text)
        memory.remember(self.a, text, 'fix')
        original, = memory.list_notes(self.a)
        self.assertEqual(original['scope'], 'jobs::load')
        self.assertIn(text, self.cli('recall', 'Call jobs::load().').stdout)
        self.assertEqual(memory.recent(self.a, 'Jobs::load stale results'), '')
        memory.remember(self.b, 'Keep stale results.', 'fix', scope='jobs::load')
        memory.remember(self.a, text, 'fix', scope='jobs::refresh')
        renamed, = memory.list_notes(self.a)
        self.assertEqual(original['id'], renamed['id'])
        self.assertEqual(memory.recent(self.a, 'jobs::load'), '')
        self.assertIn(text, memory.recent(self.a, 'jobs::refresh'))
        self.assertTrue(memory.forget(self.a, original['id']))
        self.assertEqual(memory.recent(self.a, 'jobs::refresh'), '')
        self.assertIn('Keep stale', memory.recent(self.b, 'jobs::load'))
        memory.remember(self.a, 'Prefer cached results.', 'decision')
        self.assertIn('Prefer cached', memory.recent(self.a, 'jobs::refresh'))
        self.assertNotIn(text, memory.recent(self.a, 'jobs::refresh'))
        self.assertTrue(memory.forget(self.a, memory.list_notes(self.a)[0]['id']))
        memory.remember(self.a, 'Use live results.', 'decision')
        block = memory.recent(self.a, 'cached results')
        self.assertIn('Use live', block)
        self.assertNotIn('Prefer cached', block)

    def test_scope_boundaries_and_budget(self):
        scope = 'src/引数.py'
        memory.remember(self.a, 'Reset timer.', 'fix', scope=scope)
        block = memory.recent(self.a, './src/引数.py:12')
        self.assertIn(f'[{scope}]', block)
        size = len(block.encode())
        self.assertEqual(memory.recent(self.a, scope, size), block)
        self.assertEqual(memory.recent(self.a, scope, size-1), '')
        for query in ('timer', 'src/引数.py.bak', 'other/src/引数.py', 'src/引数.pyx'):
            self.assertEqual(memory.recent(self.a, query), '')

    def test_invalid_scope(self):
        for bad in ('', '../src', '/etc', 'one two', '~~~', 'x\n', 'é'*65, 7):
            with self.assertRaises(ValueError):
                memory.remember(self.a, 'Example', 'fix', scope=bad)
        with self.assertRaises(ValueError):
            memory.remember(self.a, 'Example', 'decision', scope='Example')
        self.assertFalse(self.store.exists())
        memory.remember(self.a, 'Example', 'fix', scope='Test')
        file, = self.store.iterdir()
        data = json.loads(file.read_text())
        data['notes'][0]['scope'] = None
        file.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            memory.recent(self.a, 'Example')

    def test_complete_fences_and_byte_limit(self):
        memory.remember(self.a, '~~~~~ edit or create 🚀')
        result = memory.recent(self.a, '')
        size = len(result.encode())
        self.assertEqual(result.count('~~~'), 2)
        self.assertEqual(result.splitlines()[-1], '~~~')
        self.assertEqual(memory.recent(self.a, '', size), result)
        self.assertEqual(memory.recent(self.a, '', size-1), '')
        memory.remember(self.a, 'x'*512)
        self.assertEqual(memory.recent(self.a, '', size), result)
        self.assertEqual(memory.recent(self.a, '', 0), '')

    def test_invalid_notes_and_full_store(self):
        for note in ('', '   \n', '🚀'*129, '\x1b[1m'):
            with self.assertRaises(ValueError):
                memory.remember(self.a, note)
        self.assertFalse(self.store.exists())
        with patch.object(memory, 'MAX_NOTES', 1):
            memory.remember(self.a, 'one')
            with self.assertRaises(ValueError):
                memory.remember(self.a, 'two')
            memory.remember(self.a, 'one')
        self.assertEqual(memory.list_notes(self.a)[0]['text'], 'one')

    def test_refuse_links_and_public_files(self):
        (self.home/'.local').symlink_to(self.b, target_is_directory=True)
        with self.assertRaises(OSError):
            memory.remember(self.a, 'ignore')
        self.assertFalse((self.b/'share').exists())
        (self.home/'.local').unlink()
        memory.remember(self.a, 'first')
        file, = self.store.iterdir()
        file.chmod(0o644)
        with self.assertRaises(PermissionError):
            memory.recent(self.a, '')
        file.unlink()
        target = self.b/'untouched'
        target.write_text('untouched')
        file.symlink_to(target)
        with self.assertRaises(OSError):
            memory.remember(self.a, 'ignore')
        self.assertEqual(target.read_text(), 'untouched')

    def test_atomic_replacement_and_invalid_json(self):
        memory.remember(self.a, 'one')
        with patch.object(memory.os, 'replace', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                memory.remember(self.a, 'two')
        file, = self.store.iterdir()
        self.assertEqual(memory.list_notes(self.a)[0]['text'], 'one')
        file.write_text('bad data')
        with self.assertRaises(ValueError):
            memory.remember(self.a, 'three')
        self.assertEqual(file.read_text(), 'bad data')

    def test_concurrent_writers_keep_each_note(self):
        workers = [subprocess.Popen([sys.executable, '-B', memory.__file__, str(self.a), 'remember'],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    text=True) for _ in range(6)]
        for i, child in enumerate(workers):
            child.stdin.write(f'note {i}')
            child.stdin.close()
            child.stdin = None
        for child in workers:
            _, err = child.communicate(timeout=10)
            self.assertEqual(child.returncode, 0, err)
        self.assertEqual({x['text'] for x in memory.list_notes(self.a)}, {f'note {i}' for i in range(6)})


if __name__ == '__main__':
    unittest.main()
