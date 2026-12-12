"""Public, synthetic examples for feedback. The 62 original checks stay separate."""
EXAMPLES = {
    'py_cursor': ('page([(2,8),(2,6),(4,3),(1,5)],None)', [3,6,8,5]),
    'cpp_bucket': ('bucket(-17,5)', -20),
    'js_price': ('price(0,"JPY")', '0 JPY'),
    'py_retry': ("accept([('z',3,False),('z',3,True),('z',3,True)])", [1]),
    'cpp_ring': ('readLog({7,3,8,4},2,1)', 7),
    'js_async': ('run([["start",4],["start",0],["ok",4,9]])', [None,True]),
    'py_rle': ("pack('xyy')", [['x',1],['y',2]]),
    'cpp_mask': ('field(53,2,3)', 5),
    'js_merge': ('apply([4,2],{y:0})', [4,0]),
    'py_weight': ('best([(1,2,5),(2,4,4)])', 9),
    'cpp_window': ('span({4,0,1,2},3)', 3),
    'js_lru': ('cache(2,[[3,1],[4,1],[3],[5,1]])', [[3,1],[5,1]]),
}
