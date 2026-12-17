"""Reduce private host events on the lab device. Emit only whitelisted aggregate fields."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys

MODULES = {'cuda': 'ista124/full/candidate.so', 'base': 'llama.cpp/build/bin/libggml-base.so.1',
           'model': 'coding-build/shortlist/libllama.so.1', 'common': 'tune/compact/libllama-common.so.1',
           'server': 'router/r6/libllama-server-impl.so'}
KINDS = set('draft inject process selector ubatch build alloc inputs graph stream_sync event_sync device_sync up down'.split())
# Only these static source labels may leave the private machine.
LABELS = ('ggml_backend_cuda_buffer_set_tensor', 'ggml_backend_cuda_buffer_get_tensor',
          'ggml_backend_cuda_set_tensor_async', 'ggml_backend_cuda_get_tensor_async',
          'ggml_backend_tensor_set_async', 'ggml_backend_tensor_get_async',
          'ggml_backend_tensor_set', 'ggml_backend_tensor_get',
          'ggml_backend_sched_compute_splits', 'ggml_backend_sched_graph_compute_async',
          'llm_graph_input_qwen4exp_ple', 'llm_graph_input_embd_h', 'llm_graph_input_cross_embd',
          'llm_graph_input_embd', 'llm_graph_input_pos', 'llm_graph_input_attn',
          'llm_graph_input', 'llm_graph_result::set_inputs', 'llama_context::process_ubatch',
          'llama_context::graph_compute', 'llama_context::decode', 'llama_process',
          'llama_get_embeddings_nextn', 'common_speculative_impl_draft_dflash2::draft',
          'common_speculative_impl_draft_dflash::process', 'common_speculative_process',
          'common_speculative_draft', 'server_context_impl::update_slots')


def require(valid):
    if not valid:
        raise ValueError('Incomplete or inconsistent host trace')


@dataclass(frozen=True)
class Event:
    kind: str
    enter: int
    cpu_in: int
    leave: int
    cpu_out: int
    resume: int
    cpu_resume: int
    frames: tuple = ()

    def start(self):
        return self.enter, self.cpu_in

    def end(self):
        return self.leave, self.cpu_out

    def after(self):
        return self.resume, self.cpu_resume


def read(lines, start, end):
    require(len(lines) >= 3 and lines[0] == f'ista128-v1 {len(lines)-2}' and lines[-1] == 'done')
    require(0 < start < end and len(lines) <= 131074)
    events = []
    lanes = set()
    for raw in lines[1:-1]:
        kind, lane, *rest = raw.split()
        require(kind in KINDS and int(lane) > 0 and 6 <= len(rest) <= 30)
        e = Event(kind, *map(int, rest[:6]), tuple(rest[6:]))
        require(0 < e.enter <= e.leave <= e.resume and 0 <= e.cpu_in <= e.cpu_out <= e.cpu_resume)
        require(all(re.fullmatch(r'[a-z]+:[0-9a-f]{1,10}', f) and f.split(':')[0] in MODULES for f in e.frames))
        if start <= e.enter < end:
            require(e.resume <= end and bool(e.frames) == (kind in ('up', 'down')))
            lanes.add(lane)
            events.append(e)
    require(len(lanes) == 1 and events == sorted(events, key=lambda e: e.enter))
    return events


def symbols(events, root):
    by_module = defaultdict(set)
    for event in events:
        for frame in event.frames:
            module, offset = frame.split(':')
            by_module[module].add(offset)
    labels = {}
    for module, offsets in by_module.items():
        data = sorted(offsets)
        proc = subprocess.run(['/usr/bin/addr2line', '-C', '-f', '-e', root / MODULES[module]],
                              input=''.join('0x'+x+'\n' for x in data), capture_output=True,
                              text=True, check=True, timeout=30)
        names = proc.stdout.splitlines()
        require(len(names) == len(data)*2)
        for offset, name in zip(data, names[::2]):
            label = next((k for k in LABELS if k in name), 'other')
            labels[module+':'+offset] = module+'.'+label
    return labels


def summarize(events, names):
    starts = [i for i, e in enumerate(events) if e.kind == 'draft']
    require(len(starts) >= 3)
    metrics = defaultdict(list)
    sites = Counter()
    patterns = Counter()
    copies = Counter()
    first = {}

    def add(name, a, b):
        require(b[0] >= a[0] and b[1] >= a[1])
        metrics[name].append((b[0]-a[0], b[1]-a[1]))

    for i, j in zip(starts, starts[1:]):
        block = events[i:j]
        draft = block[0]
        require(max(e.resume for e in block) <= events[j].enter)
        add('cycle', draft.start(), events[j].start())
        active = []
        seen = Counter()
        prior = None
        selector = None
        target = None
        phases = []
        last_sync = None
        last_graph = None
        for e in block:
            while active and e.enter >= active[-1].leave:
                active.pop()
            require(not active or e.resume <= active[-1].leave)
            parents = {a.kind: a for a in active}
            phase = ('draft' if 'draft' in parents or e.kind == 'draft' else
                     'inject' if 'inject' in parents or e.kind == 'inject' else
                     'target' if 'process' in parents or e.kind == 'process' else 'outside')
            if e.kind == 'process' and phase == 'target' and target is None:
                target = e
                add('draft_return_to_target', draft.end(), e.start())
            if e.kind == 'selector' and phase == 'draft':
                selector = e
            if e.kind == 'ubatch' and 'process' in parents:
                add(phase+'.process_to_ubatch', parents['process'].start(), e.start())
            if e.kind == 'inputs' and 'ubatch' in parents:
                add(phase+'.ubatch_to_inputs', parents['ubatch'].start(), e.start())
            if e.kind.endswith('_sync'):
                last_sync = e
            if e.kind == 'graph':
                last_graph = e
            if e.kind in ('up', 'down'):
                seen[phase, e.kind] += 1
                key = f'{phase}.{e.kind}{seen[phase, e.kind]}'
                phases.append(key)
                copies[e.kind] += 1
                # IDs are local ordinals only. No offsets or arbitrary symbol text in the report.
                site = first.setdefault(e.frames, len(first)+1)
                labels = tuple(dict.fromkeys(names[f] for f in e.frames))
                sites[key, site, labels] += 1
                add('unwind', e.end(), e.after())
                for name in ('process', 'inputs'):
                    if name in parents:
                        add(key+'.from_'+name, parents[name].start(), e.start())
                if e.kind == 'up':
                    if prior and prior.kind == 'down':
                        add(key+'.after_readback_submission', prior.after(), e.start())
                    if last_sync and last_sync.resume <= e.enter:
                        add(key+'.after_sync', last_sync.after(), e.start())
                    if last_graph and last_graph.resume <= e.enter:
                        add(key+'.after_graph', last_graph.after(), e.start())
                prior = e
            add(phase+'.'+e.kind, e.start(), e.end())
            active.append(e)
        patterns[tuple(phases)] += 1
        if selector:
            add('selector_return_to_draft_return', selector.end(), draft.end())
            if target:
                add('selector_return_to_target', selector.end(), target.start())

    def stats(rows):
        result = dict(count=len(rows))
        for k, values in zip(('wall', 'thread_cpu'), zip(*rows)):
            result[k+'_mean_us'] = round(sum(values)/len(values)/1000, 3)
            result[k+'_median_us'] = round(median(values)/1000, 3)
        return result

    return dict(cycles=len(starts)-1, transfers=dict(copies),
                patterns=[dict(sequence=p, count=c) for p, c in patterns.most_common()],
                sites=[dict(boundary=k, site=n, stack=s, count=c) for (k,n,s), c in sites.most_common()],
                spans={k:stats(v) for k,v in sorted(metrics.items())})


def analyze(private, root):
    start, end = map(int, (private/'window.private').read_text().split())
    events = read((private/'events.private').read_text().splitlines(), start, end)
    labels = symbols(events, root)
    return summarize(events, labels)


if __name__ == '__main__':
    print(json.dumps(analyze(Path(sys.argv[1]), Path.cwd()), indent=2))
