import json
import sqlite3
import unittest

from timeline import overlap, summarize


class TimelineTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE StringIds (id, value);
            INSERT INTO StringIds VALUES
                (1,'cudaGraphLaunch_v10000'),(2,'cudaMemcpyAsync_v3020'),
                (3,'cudaStreamSynchronize_v3020'),(4,'mul_mat_vec_q_moe'),
                (5,'private_name');
            CREATE TABLE CUPTI_ACTIVITY_KIND_RUNTIME (start,end,correlationId,nameId);
            INSERT INTO CUPTI_ACTIVITY_KIND_RUNTIME VALUES
                (0,2,1,2), (8,9,2,1), (30,31,3,1), (31,51,4,3), (52,56,5,2);
            CREATE TABLE CUPTI_ACTIVITY_KIND_KERNEL (start,end,correlationId,globalPid,deviceId,shortName);
            INSERT INTO CUPTI_ACTIVITY_KIND_KERNEL VALUES
                (10,20,2,6,0,4), (40,50,3,6,0,5);
            CREATE TABLE CUPTI_ACTIVITY_KIND_MEMCPY (start,end,correlationId,globalPid,deviceId,copyKind,bytes);
            INSERT INTO CUPTI_ACTIVITY_KIND_MEMCPY VALUES
                (5,10,1,6,0,1,4), (25,30,2,6,0,8,32), (55,65,5,6,0,2,96);
        """)

    def test_graph_includes_copies_and_counts_each_gap_once(self):
        data = summarize(self.db)
        self.assertNotIn('private_name', json.dumps(data))
        self.assertEqual(data['span_ms'], 60/1e6)
        self.assertEqual(data['gaps']['ms'], 20/1e6)
        self.assertEqual(data['sync_within_span']['ms'], 20/1e6)
        self.assertEqual(data['sync_during_gaps']['ms'], 10/1e6)
        self.assertTrue(data['direct_graph_screen_pass'])
        edges = {row['edge']: row for row in data['edges']}
        self.assertEqual(edges['between_graphs']['ms'], 10/1e6)
        self.assertEqual(edges['inside_graph']['ms'], 5/1e6)
        self.assertEqual(edges['graph_to_D2H_96']['before_api_ms'], 2/1e6)
        run, = data['graph_runs']
        self.assertEqual((run['launches'], run['moe_calls'], run['mean_ms']), (2, 1, 40/1e6))

    def test_replay_boundaries(self):
        self.db.execute('DELETE FROM CUPTI_ACTIVITY_KIND_MEMCPY WHERE start=5')
        self.db.execute('UPDATE CUPTI_ACTIVITY_KIND_KERNEL SET start=31 WHERE start=40')
        data = summarize(self.db)
        self.assertEqual(data['graph_runs'], [])  # Left edge truncated.
        self.assertFalse(data['direct_graph_screen_pass'])

    def test_ambiguous_data(self):
        for sql in [
            'DELETE FROM CUPTI_ACTIVITY_KIND_RUNTIME WHERE correlationId=3',
            'UPDATE CUPTI_ACTIVITY_KIND_KERNEL SET deviceId=1',
            'UPDATE CUPTI_ACTIVITY_KIND_KERNEL SET end=29 WHERE start=10',
            'CREATE TABLE CUPTI_ACTIVITY_KIND_MEMSET (start,end)',
        ]:
            with self.subTest(sql=sql), self.assertRaises(ValueError):
                self.db.execute('SAVEPOINT mutate')
                try:
                    self.db.execute(sql)
                    summarize(self.db)
                finally:
                    self.db.execute('ROLLBACK TO mutate')

    def test_intersection(self):
        self.assertEqual(overlap([(5, 8), (10, 30)], [(0, 5), (7, 12), (14, 17), (25, 36)]), 11)


if __name__ == '__main__':
    unittest.main()
