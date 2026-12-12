"""Compare actual libllama penalty output and timing without loading model weights."""
import ctypes as c
import hashlib
import json
import time
import sys

class Token(c.Structure):
    _fields_ = [("id", c.c_int32), ("logit", c.c_float), ("p", c.c_float)]

class Candidates(c.Structure):
    _fields_ = [("data", c.POINTER(Token)), ("size", c.c_size_t),
                ("selected", c.c_int64), ("sorted", c.c_bool)]


def test(path):
    dll = c.CDLL(path)
    dll.llama_sampler_init_penalties.argtypes = [c.c_int32,c.c_int32,c.c_float,c.c_float,c.c_float]
    dll.llama_sampler_init_penalties.restype = c.c_void_p
    dll.llama_sampler_apply.argtypes = [c.c_void_p,c.POINTER(Candidates)]
    dll.llama_sampler_accept.argtypes = [c.c_void_p,c.c_int32]
    dll.llama_sampler_free.argtypes = [c.c_void_p]
    for func in (dll.llama_sampler_free, dll.llama_sampler_accept, dll.llama_sampler_apply):
        func.restype = None
    outputs = []
    for kind, ids, size in [('ordered',range(248320),248320),('reversed',range(63,-1,-1),64),
                            ('duplicate',[0,1,1,3],4),('partial',[2,4,3],64),('empty',[],64)]:
        data = (Token*len(ids))()
        for i, token in enumerate(ids):
            data[i] = Token(token, (i%13-6)*0.73, 0.0)
        for repeat,freq,presence in [(1,0,1.5),(1.2,0.37,-0.3),(1,0,0)]:
            sm = dll.llama_sampler_init_penalties(size,64,repeat,freq,presence)
            for t in list(range(min(size,64)))+[0,1,2,2,size-1]:
                dll.llama_sampler_accept(sm,t)
            arr = Candidates(data,len(ids),-1,True)
            n = 32 if size>1000 and repeat==1 and presence==1.5 else 1
            start = time.perf_counter()
            for _ in range(n):
                dll.llama_sampler_apply(sm,c.byref(arr))
            elapsed = 1000*(time.perf_counter()-start)/n
            outputs.append((kind,hashlib.sha256(bytes(data)).hexdigest(),arr.sorted))
            if n > 1:
                print(path,round(elapsed,3),'ms per dense apply')
            dll.llama_sampler_free(sm)
    return outputs

original = test("mixed/libllama.so.1")
for build in sys.argv[1:]:
    actual = test("coding-build/"+build+"/libllama.so.1")
    if actual != original:
        raise RuntimeError("Penalty output or sort state differs")
    print(build, len(actual), "matches")
