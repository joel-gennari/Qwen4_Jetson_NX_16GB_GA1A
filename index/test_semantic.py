"""Deterministic checks using a tiny repository and private cache."""
import json
import os
import sys
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import retrieval
import semantic


class Semantic(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.home=Path(td.name).resolve()
        env=patch.dict(os.environ,HOME=str(self.home),QWEN4_SEMANTIC='1')
        env.start()
        self.addCleanup(env.stop)
        self.repo=self.home/'sample'
        self.repo.mkdir()
        subprocess.run(['git','init','-q',str(self.repo)],check=True)

    def populate(self,files):
        for name,body in files.items():
            (self.repo/name).write_text(body)
        subprocess.run(['git','-C',str(self.repo),'add','.'],check=True)

    def test_screening_and_switch(self):
        self.populate({'LoginView.py':'pass','secrets.py':'def login(): pass'})
        q='Why can I no longer sign in through authentication?'
        with patch.object(semantic,'neighbors',side_effect=AssertionError):
            result=retrieval.retrieve(self.repo,q)
            self.assertEqual(result['semantic'],'glossary')
            self.assertEqual([x['path'] for x in result['selection']],['LoginView.py'])
            self.assertEqual(result['semantic_added'],1)
        with patch.dict(os.environ,QWEN4_SEMANTIC='0'):
            self.assertEqual(retrieval.retrieve(self.repo,q)['selection'],[])

    def test_anchors_and_updates(self):
        path=self.repo/'service.py'
        self.populate({path.name:'x=0\n'*200+'def serializeWorld(): pass\n'+'x=1\n'*200})
        q='How is progress saved?'
        result=retrieval.retrieve(self.repo,q,128,4)
        self.assertLessEqual(result['selected_bytes'],128)
        row,=result['selection']
        self.assertTrue(row['first_line']<=201<=row['last_line'])
        path.write_text('pass\n')
        with patch.object(semantic,'neighbors',return_value=[]):
            self.assertFalse(retrieval.retrieve(self.repo,q)['selection'])

    def test_repeated_module_prefix(self):
        self.populate({f'Location{i}.py':f'def available_{i}(): pass' for i in range(12)})
        with patch.object(semantic,'neighbors',return_value=[{'location':0.8,'available':0.8}]):
            self.assertFalse(retrieval.retrieve(self.repo,'Where is birch?')['selection'])

    def test_vector_and_fallback(self):
        self.populate({'ShuttleEngine.py':'pass'})
        q='Where are rockets?'
        with patch.object(semantic,'neighbors',return_value=[{'shuttle':0.94}]):
            result=retrieval.retrieve(self.repo,q)
            self.assertEqual(result['semantic'],'local')
            self.assertEqual(result['selection'][0]['path'],'ShuttleEngine.py')
        with patch.object(semantic,'neighbors',return_value=[]):
            result=retrieval.retrieve(self.repo,q)
            self.assertEqual(result['semantic'],'fallback')
            self.assertFalse(result['selection'])

    def test_exact_search_and_lexical_slots(self):
        self.populate({'InvoiceTools.py':'def getTotal(): pass','CostModel.py':'pass'})
        with patch.object(semantic,'neighbors',side_effect=AssertionError):
            for q in ('Invoice Tools','getTotal','please explain getTotal()','invoice_tools','InvoiceTools.py'):
                self.assertEqual(retrieval.retrieve(self.repo,q)['semantic'],'exact')
        original=list('abcde')
        related={'e':(1,), 'f':(2,), 'g':(3,)}
        self.assertEqual(semantic.combine(original,related,4),list('abgf'))
        self.assertEqual(semantic.combine(original,related,1),['a'])

    def test_default_preserves_rank_and_excerpt_budget(self):
        self.populate({**{f'File{i}.py':'buyer = 1\n'*90 for i in range(4)},
                       'CustomerList.py':'pass','ShopperList.py':'pass'})
        q='Who is the buyer?'
        for limit in [4,8]:
            with patch.dict(os.environ,QWEN4_SEMANTIC='0'):
                baseline=retrieval.retrieve(self.repo,q,400,limit,expand=True)
            with patch.object(semantic,'expand',side_effect=AssertionError):
                result=retrieval.retrieve(self.repo,q,400,limit)
            self.assertEqual(len(result['selection']),4)
            self.assertEqual(result['selection'],baseline['selection'])
            self.assertEqual(result['selected_bytes'],baseline['selected_bytes'])
            self.assertEqual(result['semantic_added'],0)
            expanded=retrieval.retrieve(self.repo,q,400,limit,expand=True)
            self.assertEqual(expanded['semantic_added'],2)
            self.assertLessEqual(expanded['selected_bytes'],400)

    def test_cli_opt_in(self):
        self.populate({'buyer_names.py':'pass','customer.py':'pass'})
        args=[sys.executable,'-B',retrieval.__file__,self.repo,'Where is the buyer?']
        self.assertEqual(json.loads(subprocess.check_output(args))['semantic_added'],0)
        mixed=json.loads(subprocess.check_output([*args,'--expand']))
        self.assertEqual(mixed['semantic_added'],1)

    def test_vector_reuse_and_invalidation(self):
        semantic.clear_cache()
        self.addCleanup(semantic.clear_cache)
        with patch.object(semantic.sys,'platform','darwin'), patch.object(Path,'is_file',return_value=True), patch.object(semantic.subprocess,'run') as run:
            run.return_value.stdout='[{"shuttle":0.8}]'
            first=semantic.neighbors(['rockets'],['shuttle'])
            first[0].clear()
            self.assertEqual(semantic.neighbors(['rockets'],['shuttle']),[{'shuttle':0.8}])
            self.assertEqual(run.call_count,1)
            semantic.neighbors(['rockets'],['shuttle','moon'])
            semantic.neighbors(['planes'],['shuttle','moon'])
            semantic.clear_cache()
            semantic.neighbors(['planes'],['shuttle','moon'])
            self.assertEqual(run.call_count,4)

    def test_bad_native_output(self):
        with patch.object(semantic.sys,'platform','darwin'), patch.object(Path,'is_file',return_value=True), \
             patch.object(semantic.subprocess,'run') as run:
            run.return_value.stdout='[{"unexpected":0.8}]'
            self.assertEqual(semantic.neighbors(['test'],['probe']),[])
            run.side_effect=subprocess.TimeoutExpired('swift',5)
            self.assertEqual(semantic.neighbors(['test'],['probe']),[])


if __name__=='__main__':
    unittest.main()
