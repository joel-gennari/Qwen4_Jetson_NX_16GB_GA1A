"""Local synthetic checks. No project files or running model required."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pairs import compare
from scope import eligible, export_bundle, plan, terms, tracked


class ScopeTest(unittest.TestCase):
    def test_path_exclusions(self):
        for name in ('.hidden/a.py', 'private/a.py', 'vendor/lib.js', 'lib.min.js',
                     'assets/example.cpp','fixtures/secrets.php','build/util.hpp',
                     'archive/app.cpp','src/generated/b.h','argos/engine.cpp',
                     'src/../../elsewhere/main.py'):
            self.assertFalse(eligible(Path(name)))
        self.assertTrue(eligible(Path('src/main.cpp')))

    def test_tracked_regular_files_only(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root = Path(tmp)
            (root/'src').mkdir()
            (root/'src/a.cpp').write_bytes(b'source')
            (root/'linked').symlink_to(root/'src')
            (root/'link.cpp').symlink_to(root/'src/a.cpp')
            names = ['src/a.cpp','linked/a.cpp','link.cpp','gone.py']
            raw = b''.join(b'100644 id 0\t'+n.encode()+b'\0' for n in names)
            with patch('scope.subprocess.check_output',return_value=raw):
                self.assertEqual(tracked(root), {Path('src/a.cpp'):6})

    def test_budget_and_line_positions(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp)
            source=Path('CardReader.cpp')
            test=Path('tests/card_reader_tests.cpp')
            (root/source).write_bytes(b'blank\n'*12+b'CardReader\n'*3+b'blank\n'*12)
            files={source:(root/source).stat().st_size, test:8}
            out=plan(root,files,'card reader',30,2)
            self.assertEqual(out['selected_bytes'],30)
            self.assertEqual(len(out['selection']),2)
            snippet=next(p for p in out['selection'] if not p['whole'])
            self.assertEqual((snippet['first_line'],snippet['last_line']), (13,14))
            self.assertEqual(out,plan(root,dict(reversed(list(files.items()))),'card reader',30,2))

    def test_reserve_room_for_both_roles(self):
        files={Path(p):5 for p in ('src/Board.h','src/Board.cpp','tests/BoardRenderTest.cpp')}
        rows=plan(Path('.'),files,'board',10,2)['selection']
        self.assertEqual([r['path'] for r in rows],['src/Board.cpp','tests/BoardRenderTest.cpp'])
        self.assertEqual(plan(Path('.'),files,'unrelated',10,2)['selection'],[])

    def test_bundle_is_private_and_question_last(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp)
            (root/'reader.py').write_bytes(b'pass\nreader()\npass\n')
            result=plan(root,{Path('reader.py'):19},'reader',9,1)
            dest=root/'a.txt'
            size=export_bundle(root,result,dest,'Describe this.')
            self.assertEqual(dest.stat().st_mode & 0o777, 0o600)
            self.assertEqual(size, dest.stat().st_size)
            self.assertNotIn('pass',dest.read_text())
            self.assertIn('reader()',dest.read_text())
            self.assertIn('~~~\nFile "reader.py"',dest.read_text())
            self.assertIn('~~~\n\nQuestion',dest.read_text())
            self.assertTrue(dest.read_text().endswith('Describe this.\n'))
            with self.assertRaises(FileExistsError):
                export_bundle(root,result,dest,'Another question')
            second=root/'b.txt'
            export_bundle(root,result,second,'Correct this.')
            self.assertEqual(dest.read_text().split('Question\n')[0],
                             second.read_text().split('Question\n')[0])

    def test_bundle_refuses_symlinks(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp)
            (root/'reader.py').write_bytes(b'pass')
            result=plan(root,{Path('reader.py'):4},'reader',8,1)
            (root/'alias').symlink_to(root)
            (root/'link').symlink_to(root/'output.txt')
            for dest in (root/'link', root/'alias/output.txt'):
                with self.assertRaises(OSError):
                    export_bundle(root,result,dest)
            (root/'reader.py').rename(root/'moved.py')
            (root/'reader.py').symlink_to(root/'moved.py')
            with self.assertRaises(OSError):
                export_bundle(root,result,root/'output.txt')
            self.assertFalse((root/'output.txt').exists())

    def test_pair_scenario_uses_body_and_inclusive_cap(self):
        self.assertEqual(terms('CardReader'),terms('card_reader_tests'))
        files={Path('src/CardReader.h'): 5, Path('src/CardReader.cpp'):12280,
               Path('tests/card_reader_tests.cpp'):8, Path('tests/unmatched_test.cpp'):1}
        result=compare(files)
        self.assertEqual((result['named_tests'],result['matched'],result['8K_fit_scenario']), (2,1,1))
        files[Path('src/CardReader.cpp')]+=1
        self.assertEqual(compare(files)['8K_fit_scenario'],0)


if __name__=='__main__':
    unittest.main()
