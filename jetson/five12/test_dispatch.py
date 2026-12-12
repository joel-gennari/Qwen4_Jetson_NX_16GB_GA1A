import sqlite3
import unittest

from dispatch import inspect


class Dispatch(unittest.TestCase):
    def test_intervening_kernel_and_stream_boundary(self):
        with sqlite3.connect(':memory:') as db:
            db.executescript("""
                CREATE TABLE StringIds(id,value);
                INSERT INTO StringIds VALUES (1,'pair_routes'),(2,'reuse_down'),(3,'plan14'),
                    (4,'grouped15'),(5,'other'),(6,'Graph Node Creation');
                CREATE TABLE CUDA_GRAPH_NODE_EVENTS(graphNodeId,nameId);
                INSERT INTO CUDA_GRAPH_NODE_EVENTS VALUES (12,6);
                CREATE TABLE CUPTI_ACTIVITY_KIND_KERNEL(streamId,start,end,shortName,gridId,graphNodeId);
                INSERT INTO CUPTI_ACTIVITY_KIND_KERNEL VALUES
                    (1,10,12,1,1,11),(1,300012,300013,5,3,13),
                    (1,300014,300015,1,4,14),(1,300016,300017,2,5,15),
                    (1,300018,300019,1,6,16),(2,13,15,3,7,17);
            """)
            with self.assertRaisesRegex(ValueError,'Missing path'):
                inspect(db)
            db.execute('INSERT INTO CUPTI_ACTIVITY_KIND_KERNEL VALUES (2,16,17,4,8,18)')
            result = inspect(db)
            rows = result['pair_routes']
            self.assertEqual(rows['grid_id_jump_two'],1)
            self.assertEqual(rows['intervening_node_created'],1)
            self.assertEqual(rows['gap_us_min_median_max'],[300.0]*3)
            self.assertEqual(rows['next_kernels'],['other'])
            self.assertEqual(rows['end_of_stream'],1)
            self.assertEqual(rows['consumer_records'],1)
            self.assertEqual(result['plan14']['unexpected_successors'],0)
