"""Tests use only synthetic files and a temporary private HOME."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import retrieval as r


class Retrieval(unittest.TestCase):
    def setUp(self):
        box=tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.home=Path(box.name).resolve()
        env=patch.dict(os.environ,HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.root=self.home/'sample'
        subprocess.run(['git','init','-q',str(self.root)],check=True)

    def write(self,name,content):
        path=self.root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(content if isinstance(content,bytes) else content.encode())
        subprocess.run(['git','-C',str(self.root),'add','--',name],check=True)
        return path

    def names(self,*args,**kwargs):
        return [x['path'] for x in r.retrieve(self.root,*args,**kwargs)['selection']]

    def test_declaration_body_and_expansion(self):
        self.write('ledger.py','def calculateFreight(box):\n    return distance(box) * 5\n')
        self.write('a.py','def check(): return calculateFreight(package)\n')
        self.write('shipping.py','def distance(obj): return obj.travel\n')
        self.write('irrelevant.py','def forecast(): pass\n')
        result=r.retrieve(self.root,'where is calculateFreight defined?')
        selected=[s['path'] for s in result['selection']]
        self.assertEqual(selected[0],'ledger.py')
        self.assertEqual(set(selected),{'ledger.py','a.py','shipping.py'})
        self.assertEqual(result['linked'],1)

    def test_header_link(self):
        self.write('include/wheel.hpp','struct Wheel {};\n')
        self.write('rider.cpp','#include "wheel.hpp"\nvoid adjustTorque() { }\n')
        self.assertEqual(self.names('adjustTorque'),['rider.cpp','include/wheel.hpp'])

    def test_exact_pair(self):
        self.write('models/Foliage.cpp','void tint() { }\n')
        self.write('tests/FoliageTest.cpp','void regression() { }\n')
        self.write('other.py','class Foliage: pass\n')
        self.assertEqual(set(self.names('Foliage',limit=2)),
                         {'models/Foliage.cpp','tests/FoliageTest.cpp'})

    def test_private_index_and_incremental_refresh(self):
        path=self.write('logic.py','def headwind(): pass\n')
        stats=r.retrieve(self.root,'headwind')
        self.assertEqual(stats['indexed_files'],1)
        cache=r.private_database(self.root)
        self.assertEqual(stat.S_IMODE(cache.parent.stat().st_mode),0o700)
        self.assertEqual(stat.S_IMODE(cache.stat().st_mode),0o600)
        with closing(sqlite3.connect(cache)) as db:
            self.assertEqual(db.execute('select tokens from words').fetchall(),[(None,)])
        self.assertEqual(r.retrieve(self.root,'headwind')['refreshed'],0)
        t=path.stat().st_mtime_ns
        path.write_text('def tailwind(): pass\n')
        os.utime(path,ns=(t,t))
        self.assertEqual(self.names('headwind'),[])
        self.assertEqual(self.names('tailwind'),['logic.py'])
        path.unlink()
        cold=r.retrieve(self.root,'tailwind')
        self.assertEqual(cold['deleted'],1)
        self.assertFalse(cold['selection'])

    def test_filtered_files_and_source_symlink(self):
        path=self.write('module.py','def aurora(): pass\n')
        self.write('secrets.py','def aurora(): pass\n')
        self.write('generated/other.py','def aurora(): pass\n')
        self.write('broken.py',b'aurora\xff')
        self.write('binary.py',b'aurora\0')
        self.write('huge.py',b'aurora'+b'x'*r.MAX_SIZE)
        (self.root/'untracked.py').write_text('aurora')
        self.assertEqual(self.names('aurora'),['module.py'])
        path.unlink()
        path.symlink_to(self.root/'secrets.py')
        self.assertFalse(self.names('aurora'))

    def test_anchor_and_byte_budget(self):
        path=self.write('source.py','x=1\n'*430+'def potionStrength(): return "🛶"\n'+'y=4\n'*300)
        result=r.retrieve(self.root,'potion strength',128,1)
        row,=result['selection']
        self.assertFalse(row['whole'])
        lines=path.read_bytes().splitlines(keepends=True)
        raw=b''.join(lines[row['first_line']-1:row['last_line']])
        self.assertIn(b'potionStrength',raw)
        self.assertEqual(len(raw),result['selected_bytes'])
        self.assertLessEqual(len(raw),128)
        bundle=self.home/'review.txt'
        r.scope.export_bundle(self.root,result,bundle,'Fix it.')
        self.assertIn(raw,bundle.read_bytes())

    def test_isolation_and_query_syntax(self):
        self.write('logic.py','def headwind(): pass\n')
        self.assertEqual(self.names('"headwind" OR (*) AND [x]'),['logic.py'])
        self.assertEqual(self.names('???'),[])
        self.assertEqual(self.names('unknown_symbol_56789'),[])
        other=self.home/'other'
        subprocess.run(['git','init','-q',str(other)],check=True)
        self.assertEqual(r.retrieve(other,'headwind')['selection'],[])
        self.assertNotEqual(r.private_database(other),r.private_database(self.root))

    def test_cache_link_refusal(self):
        cache=r.private_database(self.root)
        cache.unlink()
        outside=self.home/'outside'
        outside.write_text('do not touch')
        cache.symlink_to(outside)
        with self.assertRaises(OSError):
            self.names('hello')
        self.assertEqual(outside.read_text(),'do not touch')

    def test_cache_parent_link_refusal(self):
        external=self.home/'outside'
        external.mkdir()
        (self.home/'.local').symlink_to(external)
        with self.assertRaises(OSError):
            self.names('hello')
        self.assertEqual(list(external.iterdir()),[])

    def test_budget_constraints_and_stable_order(self):
        self.write('b.py','def torque(): pass\n')
        self.write('a.py','def torque(): pass\n')
        self.assertEqual(self.names('torque'),['a.py','b.py'])
        for budget,limit in ((0,3),(1,-1)):
            with self.assertRaises(ValueError):
                r.retrieve(self.root,'torque',budget,limit)
        self.assertFalse(self.names('torque',budget=2))


if __name__=='__main__':
    unittest.main()
