from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from jetson.ista128 import analyze, bundle, report


def sample(cycles=3):
    events = []
    for i in range(cycles):
        def event(kind, start, end, site=''):
            t = 1000 + 100 * i
            a, b = start + t, end + t
            c = b + int(bool(site))
            events.append(f'{kind} 1 {a} {a//2} {b} {b//2} {c} {c//2}' + site)
        event('draft', 0, 25)
        event('process', 1, 19)
        event('ubatch', 2, 17)
        event('inputs', 3, 7)
        event('up', 4, 5, ' cuda:123 model:321')
        event('graph', 8, 12)
        event('down', 14, 15, ' cuda:654 model:456')
        event('selector', 20, 23)
        event('stream_sync', 21, 22)
        event('process', 30, 70)
        event('ubatch', 32, 68)
        event('build', 34, 40)
        event('alloc', 41, 44)
        event('inputs', 45, 50)
        event('up', 46, 47, ' cuda:123 model:789')
        event('inject', 80, 90)
        event('process', 81, 89)
        event('up', 85, 86, ' cuda:123 model:987')
    return [f'ista128-v1 {len(events)}', *events, 'done']


class Trace(unittest.TestCase):
    def test_pipeline(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'lab'
            bundle.build(path)
            subprocess.run(['bash', '-n', path/'run'], check=True)
            shell = (path/'run').read_text()
            for marker in ['owner_idle', 'flock -n 9', 'trap restore EXIT', 'start 9>&-',
                           'g++ -std=c++17', 'router/r88', 'arm 0 tuned 4 0', 'control_check']:
                self.assertIn(marker, shell)
            self.assertNotIn('nsys', shell)
            self.assertNotIn('export LD_PRELOAD', shell)
            self.assertEqual(shell.count('tune/monitor.py'), 4)
            src = (path/'trial.py').read_text()
            for key in ["[trace]", "env.update(LD_PRELOAD=str(trace)", "task[0] != 'stock'",
                        "if proc.wait(25) != 0", "ROOT/'ista124/full'"]:
                self.assertIn(key, src)
            for code in path.glob('*.py'):
                compile(code.read_text(), str(code), 'exec')
            records = (path/'inputs.sha256').read_text().splitlines()
            self.assertEqual(len(records)+1, len(list(path.iterdir())))
            for row in records:
                digest, name = row.split()
                self.assertEqual(sha256((path/name).read_bytes()).hexdigest(), digest)

    def test_intervals_and_privacy(self):
        events = analyze.read(sample(), 999, 1300)

        def resolve(command, **kwargs):
            return subprocess.CompletedProcess(command, 0,
                stdout='llm_graph_input_embd_h::set_input(PRIVATE)\nprivate/path\n' * len(kwargs['input'].splitlines()))

        with patch.object(analyze.subprocess, 'run', side_effect=resolve):
            labels = analyze.symbols(events, Path('/unused'))
        result = analyze.summarize(events, labels)
        self.assertEqual(result['cycles'], 2)
        self.assertEqual(result['transfers'], {'up': 6, 'down': 2})
        self.assertEqual(result['spans']['target.up1.after_readback_submission']['wall_mean_us'], .030)
        self.assertEqual(result['spans']['target.up1.from_process']['wall_median_us'], .016)
        self.assertEqual(result['spans']['target.up1.after_sync']['thread_cpu_mean_us'], .012)
        self.assertEqual(result['spans']['target.build']['count'], 2)
        self.assertEqual(result['spans']['unwind']['count'], 8)
        self.assertEqual(len(result['sites']), 4)
        safe = json.dumps(result)
        for forbidden in ['cuda:123', 'model:456', 'PRIVATE', 'private/path']:
            self.assertNotIn(forbidden, safe)
        self.assertIn('model.llm_graph_input_embd_h', safe)

    def test_evidence(self):
        events = analyze.read(sample(22), 900, 5000)
        labels = {f: 'cuda.ggml_backend_cuda_buffer_set_tensor' for e in events for f in e.frames}
        data = analyze.summarize(events, labels)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = json.loads((report.CONTROL/'1.json').read_text())
            cfg.update(mode='tuned', preload_sha256='a'*64)
            (root/'0.json').write_text(json.dumps(cfg))
            smoke, stock = map(json.loads, (report.CONTROL/'1.jsonl').read_text().splitlines()[:2])
            smoke['index'] = stock['index'] = 0
            (root/'0.jsonl').write_text(json.dumps(smoke)+'\n'+json.dumps(stock))
            for name in ('exit', '0.exit'):
                (root/name).write_text('0')
            for name in ('verify', 'build', '0', 'reduce'):
                (root/f'{name}.csv').write_text('available_MiB,max_C\n1500,46\n')
            (root/'host.json').write_text(json.dumps(data))
            result = report.report(root)
            self.assertTrue(result['stock_parity'])
            self.assertEqual(result['cycles'], 21)
            for invalid in (dict(data, extra='unsanitized'), dict(data, cycles=22),
                            dict(data, transfers={'up': 1, 'down': 2})):
                with self.assertRaises(ValueError):
                    report.validate(invalid)
            data['sites'][0]['stack'] = ['cuda:123']
            with self.assertRaises(ValueError):
                report.validate(data)
            (root/'0.jsonl').write_text(json.dumps(smoke)+'\n'+json.dumps(dict(stock,sha256='x')))
            with self.assertRaises(ValueError):
                report.report(root)

    def test_bad_receipts(self):
        text = '\n'.join(sample())
        for bad in (text[:-3], text.replace('draft 1', 'draft 2', 1),
                    text.replace('cuda:123', 'rogue:123'), text.replace('model:321', 'model:path'),
                    text.replace('down ', 'bad '), text.replace('1000 500', '1090 500')):
            with self.assertRaises(ValueError):
                analyze.read(bad.splitlines(), 900, 1500)

    @unittest.skipUnless(shutil.which('c++'), 'Needs C++')
    def test_host_interposer(self):
        # Host libc substitutes only ELF enumeration and RTLD_NEXT. The actual
        # C++ wrapper, stack capture, timing and file writer run on opaque fake buffers.
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            if sys.platform == 'darwin':
                (home/'link.h').write_text("""
struct Phdr { int p_type, p_flags; uintptr_t p_vaddr, p_memsz; };
struct dl_phdr_info { const char *dlpi_name; int dlpi_phnum; Phdr *dlpi_phdr; uintptr_t dlpi_addr; };
constexpr int PT_LOAD=1, PF_X=1;
int dl_iterate_phdr(int (*f)(dl_phdr_info *,size_t,void *),void *data) {
    Phdr p{1,1,0,UINTPTR_MAX};
    dl_phdr_info info{"libggml-cuda.so.1",1,&p,0};
    return f(&info,1,data);
}""")
            source = (bundle.HERE/'trace.cpp').read_text()
            source = source.replace('void *p = dlsym(RTLD_NEXT,name);', 'void *p = fake(name);')
            source = 'void *fake(const char *);\n' + source + """
int copies = 0;
int forward(void *dst, const void *src, size_t, int, CUstream_st *) {
    if (dst != reinterpret_cast<void *>(1) || src != reinterpret_cast<void *>(2)) _exit(1);
    ++copies;
    return 37;
}
void *fake(const char *name) {
    return strcmp(name,"cudaMemcpyAsync") ? nullptr : reinterpret_cast<void *>(&forward);
}
int main() {
    activate();
    for (int kind : {1,2,3}) for (size_t n : {40959,40960}) {
        if (cudaMemcpyAsync(reinterpret_cast<void *>(1),reinterpret_cast<void *>(2),
                           n,kind,nullptr) != 37) return 1;
    }
    return copies != 6;
}"""
            exe, path = home/'test', home/'raw'
            subprocess.run(['c++', '-std=c++17', '-O2', '-x', 'c++', '-', '-I', str(home), '-o', exe],
                           check=True, text=True, input=source)
            env = dict(os.environ, ISTA128_TRACE=str(path))
            subprocess.run([exe], check=True, env=env)
            self.assertEqual([row.split()[0] for row in path.read_text().splitlines()],
                             ['ista128-v1', 'up', 'down', 'done'])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(subprocess.run([exe], env=env).returncode, 122)
