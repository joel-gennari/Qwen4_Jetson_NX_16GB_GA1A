"""A two-pass serial CUDA trace with partial edges, graph copies and overlapping waits."""
import json
import sqlite3
import unittest

from ga1a_os.trace import LOGITS, summarize


class TraceTest(unittest.TestCase):
    def setUp(self):
        db = self.db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE StringIds(id, value);
            INSERT INTO StringIds VALUES
                (1,'cudaGraphLaunch_v10000'),(2,'cudaMemcpyAsync_v3020'),
                (3,'cudaStreamSynchronize_v3020'),(4,'topk_moe_cuda'),
                (5,'down71'),(6,'void down71<(ggml_type)17, (int)4>(private_arguments)'),
                (7,'unrelated'),(8,'/private/path'),(9,'mul_mat_f');
            CREATE TABLE CUPTI_ACTIVITY_KIND_RUNTIME(start,end,correlationId,nameId);
            CREATE TABLE CUPTI_ACTIVITY_KIND_KERNEL(start,end,correlationId,globalPid,deviceId,shortName,demangledName);
            CREATE TABLE CUPTI_ACTIVITY_KIND_MEMCPY(start,end,correlationId,globalPid,deviceId,copyKind,bytes);
            INSERT INTO CUPTI_ACTIVITY_KIND_KERNEL VALUES
                (1,500,99,10,0,7,7),(202000,203000,99,10,0,7,7);
        """)
        db.execute('INSERT INTO CUPTI_ACTIVITY_KIND_MEMCPY VALUES(500,1000,0,10,0,2,?)',(LOGITS,))
        for offset in (1000, 101000):
            def add(kind, start, end, call, *args):
                row = [start + offset, end + offset, call + offset, *args]
                db.execute('INSERT INTO CUPTI_ACTIVITY_KIND_' + kind +
                           ' VALUES(' + ','.join('?' * len(row)) + ')', row)
            for call, start, name in [(1,2000,1),(2,6000,2),(3,9000,1),(4,19000,2),
                                      (5,21000,1),(6,96000,2)]:
                add('RUNTIME', start, start+500, call, name)
            add('RUNTIME', 0, 95000, 7, 3)
            add('RUNTIME', 93000, 98000, 8, 3)
            add('KERNEL', 3000, 6000, 1, 10, 0, 8, 8)
            add('MEMCPY', 8000, 9000, 2, 10, 0, 1, 40)
            add('KERNEL', 10000, 18000, 3, 10, 0, 9, 9)
            add('MEMCPY', 18000, 19000, 3, 10, 0, 8, 10)
            add('MEMCPY', 20000, 21000, 4, 10, 0, 2, 40)
            for i in range(40):
                add('KERNEL', 22000+i*1000, 23000+i*1000, 5, 10, 0, 4, 4)
            add('KERNEL', 62000, 94000, 5, 10, 0, 5, 6)
            add('MEMCPY', 98000, 100000, 6, 10, 0, 2, LOGITS)

    def test_partition(self):
        r = summarize(self.db)
        self.assertEqual((r['passes'], r['ms_per_pass'], r['median_ms']), (2, .1, .1))
        self.assertEqual(r['exclusive_ms_per_pass'], dict(inject=.003, draft=.008, target=.072,
                         graph_copies=.001, explicit_copies=.004, gap_before_api=.004,
                         gap_after_api_start=.008))
        self.assertEqual(r['sync_overlap_ms_per_pass'], dict(total=.098, during_gaps=.012))
        self.assertEqual(r['gap_before_api_edges'], [
            dict(previous=f'D2H_{LOGITS}', following='inject_compute', ms_per_pass=.002),
            dict(previous='target_compute', following=f'D2H_{LOGITS}', ms_per_pass=.002)])
        self.assertEqual(r['copy_bytes_per_pass'], dict(H2D=40, D2D=10, D2H=LOGITS+40))
        self.assertEqual(r['graph_launches'], [dict(inject=1,draft=1,target=1,passes=2)])
        self.assertEqual(r['kernels']['target'][1], dict(name='down71/IQ2_XS',calls=2,ms_per_pass=.032))
        self.assertNotIn('private', json.dumps(r))
        self.assertNotIn('unrelated', json.dumps(r))

    def test_direct_launches(self):
        self.db.execute("INSERT INTO StringIds VALUES (12,'cudaLaunchKernel_v7000')")
        self.db.execute("UPDATE CUPTI_ACTIVITY_KIND_RUNTIME SET nameId=12 WHERE correlationId=1005")
        r = summarize(self.db)
        self.assertEqual(r['direct_passes'], [dict(pass_number=1, direct_kernels=41, ms=.1)])
        self.assertEqual(r['exclusive_ms_per_pass']['target'], .072)

    def test_other_boundary(self):
        self.db.execute('UPDATE CUPTI_ACTIVITY_KIND_MEMCPY SET bytes=5000 WHERE bytes=?',(LOGITS,))
        with self.assertRaisesRegex(ValueError,'readbacks'):
            summarize(self.db)
        self.assertEqual(summarize(self.db, 5000)['passes'], 2)

    def test_distinguish_upload_gaps(self):
        self.db.execute('UPDATE CUPTI_ACTIVITY_KIND_RUNTIME SET start=start+250 WHERE correlationId=1002')
        r = summarize(self.db)
        self.assertEqual(r['gap_before_api_edges'][-1],
                         dict(previous='inject_compute', following='H2D_40', ms_per_pass=.000125))
        self.assertAlmostEqual(sum(e['ms_per_pass'] for e in r['gap_before_api_edges']),
                               r['exclusive_ms_per_pass']['gap_before_api'])

    def test_refuse_ambiguous_trace(self):
        for sql in [
            'DELETE FROM CUPTI_ACTIVITY_KIND_RUNTIME WHERE correlationId=1001',
            'DELETE FROM CUPTI_ACTIVITY_KIND_KERNEL WHERE start=23000',
            'UPDATE CUPTI_ACTIVITY_KIND_KERNEL SET deviceId=1',
            'UPDATE CUPTI_ACTIVITY_KIND_MEMCPY SET globalPid=2 WHERE end=1000',
            'UPDATE CUPTI_ACTIVITY_KIND_KERNEL SET end=9001 WHERE start=4000',
            'UPDATE CUPTI_ACTIVITY_KIND_KERNEL SET correlationId=1002 WHERE start=4000',
            'DELETE FROM CUPTI_ACTIVITY_KIND_MEMCPY WHERE end=101000',
            'INSERT INTO CUPTI_ACTIVITY_KIND_RUNTIME VALUES(10,11,1001,1)',
            'CREATE TABLE CUPTI_ACTIVITY_KIND_MEMSET AS SELECT 4000 AS start, 4500 AS end',
        ]:
            with self.subTest(sql=sql):
                self.db.execute('SAVEPOINT edit')
                try:
                    self.db.execute(sql)
                    with self.assertRaises(ValueError):
                        summarize(self.db)
                finally:
                    self.db.execute('ROLLBACK TO edit')
                    self.db.execute('RELEASE edit')
