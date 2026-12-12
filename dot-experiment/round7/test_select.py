"""CPU checks independent of the Jetson installation."""
import contextlib
import io
from pathlib import Path
import unittest

from driver import tables, types
from report import winners

class TestSelectors(unittest.TestCase):
    def setUp(self):
        self.log=(Path(__file__).resolve().parent/'run.txt').read_text()
        output=contextlib.redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__,None,None,None)

    def test_permutations_and_sign_masks(self):
        tables_raw=[]
        for t,n in zip(types,(256,512,1024)):
            packed=[bytes([8,25,43][(i+j)%3] for j in range(8)) for i in range(n)]
            rows=[f'0x{int.from_bytes(x,"little"):016x}' for x in packed]
            tables_raw.append(f'GGML_TABLE_BEGIN(uint64_t, {t.replace("_","")}_grid, {n})'+','.join(rows)+'GGML_TABLE_END')
        generated=tables(''.join(tables_raw))
        for n in (7,8):
            flips=generated.split(f'flips{n}[{1<<n}] = {{')[1].split('};')[0]
            masks=[int(token.strip().removesuffix("u"),16) for token in flips.split(',')]
            self.assertEqual(len(masks),1<<n)
            for k,mask in enumerate(masks):
                bits=[k>>i&1 for i in range(n)]
                if n==7: bits.append(sum(bits)%2)
                self.assertEqual([mask>>(4*i)&15 for i in range(8)],[4*b for b in bits])

    def test_selector_gates(self):
        self.assertEqual(winners(self.log),[2,0,1,1])
        with self.assertRaises(ValueError): winners(self.log.replace('0/73728','1/73728'))
        with self.assertRaises(ValueError): winners(self.log.replace('complete',''))
        with self.assertRaises(ValueError): winners(self.log.replace('438.440','nan'))
        missing='\n'.join(self.log.splitlines()[:1]+self.log.splitlines()[2:])
        with self.assertRaises(ValueError): winners(missing)

if __name__=='__main__':
    unittest.main()
