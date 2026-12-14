"""Local development screen in fresh WASI guests, never in the host interpreter."""
import hashlib
import json
from pathlib import Path
import re
import tempfile

from quality.bench51.data import _select

WASM = 'e5dc5a398b07b54ea8fdb503bf68fb583d533f10ec3f930963e02b9505f7a763'
# No host preopens, environment, sockets or inherited streams. The guest gets
# only its own program, function name and JSON inputs, never another solution.
GUEST = r'''
import sys, json
source, name, task, cases = json.load(sys.stdin)
def tuples(x):
    return tuple(map(tuples, x)) if isinstance(x, list) else x
def args(x):
    if task in ('Mbpp/2','Mbpp/261','Mbpp/744'):
        return [tuple(v) for v in x]
    if task in ('Mbpp/299','Mbpp/473'):
        return [[tuple(w) for w in v] for v in x]
    if task == 'Mbpp/413':
        return [[tuple(v) for v in x[0]], x[1]]
    if task == 'Mbpp/722':
        return [{k:tuple(v) for k,v in x[0].items()}]+x[1:]
    if task == 'Mbpp/791':
        return tuples(x)
    return x
def normalize(x):
    if isinstance(x, (list,tuple,set,frozenset)):
        seq = [normalize(y) for y in x]
        return [type(x).__name__, sorted(seq,key=repr) if isinstance(x,(set,frozenset)) else seq]
    if isinstance(x, dict):
        return ['dict',sorted([(normalize(k),normalize(v)) for k,v in x.items()],key=repr)]
    return x
ns = {}
exec(compile(source, '<solution>', 'exec'),ns)
f = ns[name]
print(json.dumps([normalize(f(*args(x))) for x in cases],allow_nan=True))
'''


class Virtual:
    def __init__(self, wasm):
        import wasmtime as w
        binary = Path(wasm).read_bytes()
        if hashlib.sha256(binary).hexdigest() != WASM:
            raise ValueError('Unexpected WASI interpreter')
        config = w.Config()
        config.consume_fuel = True
        self.engine = w.Engine(config)
        self.module = w.Module(self.engine, binary)
        self.linker = w.Linker(self.engine)
        self.linker.define_wasi()

    def evaluate(self, program, item):
        import wasmtime as w
        extra = [case for case in item['plus_input']
                 if all(not isinstance(v, int) or abs(v) <= 1000 for v in case)]
        cases = item['base_input'] + extra[:24]
        if not cases:
            raise ValueError('Missing examples')
        buf = bytearray()

        def capture(chunk):
            if len(buf) <= 1024*1024:
                buf.extend(chunk[:1024*1024+1-len(buf)])
            return len(chunk)

        with tempfile.NamedTemporaryFile() as stream, w.Store(self.engine) as store:
            stream.write(json.dumps([program, item['entry_point'], item['task_id'], cases]).encode())
            stream.flush()
            config = w.WasiConfig()
            config.argv = ['python', '-I', '-B', '-S', '-c', GUEST]
            config.stdin_file = stream.name
            config.stdout_custom = capture
            store.set_wasi(config)
            store.set_limits(memory_size=160 << 20, instances=1, memories=1)
            store.set_fuel(4_000_000_000)
            try:
                instance = self.linker.instantiate(store, self.module)
                instance.exports(store)['_start'](store)
            except w.ExitTrap as error:
                if error.code:
                    return 'error', None
            except w.Trap:
                return 'limit', None
        if len(buf) > 1024*1024:
            return 'limit', None
        try:
            result = json.loads(buf)
            if isinstance(result, list) and len(result) == len(cases):
                return 'ok', result
        except (ValueError, RecursionError):
            pass
        return 'invalid', None


def same(x, y, tol):
    if type(x) in (int, float) and type(y) in (int, float):
        return x == y or (tol > 0 and abs(x-y) <= tol)
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(same(a,b,tol) for a,b in zip(x,y))
    return type(x) is type(y) and x == y


class Screen:
    def __init__(self, vm, data, suite, split):
        self.vm = vm
        self.items = _select(data, suite, split)
        self.references = {}
        for key, item in self.items.items():
            src = item['canonical_solution']
            if suite == 'humaneval':
                src = item['prompt'] + src
            status, outputs = vm.evaluate(src, item)
            if status != 'ok':
                raise ValueError(f'Reference {key} failed with {status}')
            self.references[key] = outputs

    def grade(self, answers):
        if self.items.keys() != answers.keys():
            raise ValueError('Incomplete code answers')
        grades = {}
        for key, item in self.items.items():
            text = answers[key].strip()
            match = re.fullmatch(r'```(?:py|python)?\s*\n(.*?)\n```', text, re.S)
            status, values = self.vm.evaluate(match[1] if match else text, item)
            if status != 'ok':
                grades[key] = status
                continue
            try:
                passed = same(self.references[key], values, item['atol'])
            except (RecursionError, OverflowError):
                passed = False
            grades[key] = ('wrapper' if match else 'pass') if passed else 'wrong'
        return grades
