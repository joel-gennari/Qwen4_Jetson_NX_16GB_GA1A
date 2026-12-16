"""Isolated boost72 checkpoint comparison. No model changes or raw answers in reports."""
from hashlib import sha256
from pathlib import Path
import json
import shlex
import subprocess as sp
import sys
import time
from urllib.request import Request, urlopen

OUT = Path(__file__).resolve().parent
ROOT = Path.home() / 'qwen4'
SOURCE = 'a380767ff4b3791b4dd7ba1993f0102932ad57017847f80ecc504baefd1ac61a'
LIB = 'libllama-server-impl.so'
ANCHOR = 'const int checkpoint_offsets[] = {4 + tail, 4};'


def patch(text):
    if text.count(ANCHOR) != 1:
        raise ValueError('Unexpected r6 source')
    return text.replace(ANCHOR, '''const int end_offset =
                                slot.task->n_tokens() >= 128 && slot.task->n_tokens() <= 2048 ? 24 : 4;
                            const int checkpoint_offsets[] = {4 + tail, end_offset};''')


def verify(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('Unexpected input ' + path.name)


def build(transform=patch):
    r6 = ROOT / 'router/r6'
    src = r6 / 'server-context.cpp'
    verify(src, SOURCE)
    verify(r6/'actions.hpp', 'c08f7e9f01ed26861229e854ddc5653fdab906d0e7d0f58c88ce7798e9498213')
    verify(ROOT/'router/route.hpp', '8572c084536bc1f7b4a5bef95c450838f22b3bc62730469ad9530223b1474c3b')
    repo = ROOT / 'llama.cpp'
    if sp.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != '1f48d0c2dfbd2677bfd728649b71ef49e93afa80':
        raise ValueError('Unqualified source checkout')
    sp.run(['git','diff','--exit-code','HEAD','--','tools/server','common'],cwd=repo,check=True)
    work = OUT / 'candidate'
    work.mkdir()
    changed = work / src.name
    changed.write_text(transform(src.read_text()))
    cwd = repo/'build'
    ninja, = [line.split('=',1)[1] for line in (cwd/'CMakeCache.txt').read_text().splitlines()
              if line.startswith('CMAKE_MAKE_PROGRAM:FILEPATH=')]
    commands = sp.check_output([ninja,'-t','commands','llama-server'],
                               cwd=cwd,text=True).splitlines()
    compile_line, = [s for s in commands if s.endswith(' -c '+str(repo/'tools/server'/src.name))]
    link_line, = [s for s in commands if ' -o bin/'+LIB+' ' in s]
    flags = shlex.split(compile_line)
    obj = work/'test.o'
    sp.run(flags[:flags.index('-MD')] + ['-I'+str(ROOT/'router'),'-I'+str(r6),
           '-o',obj,'-c',changed],cwd=cwd,check=True)
    link = shlex.split(link_line.removeprefix(': && ').removesuffix(' && :'))
    link[link.index('-o')+1] = work/LIB
    link.insert(link.index('tools/server/libserver-context.a'),obj)
    sp.run(link,cwd=cwd,check=True)
    (work/'digest').write_text(sha256((work/LIB).read_bytes()).hexdigest())


def cases():
    for size, count in (('short', 0), ('medium', 20), ('long', 93)):
        prefix = ('Read these notes and answer only the final question with one capital city in English. '
                  + ''.join(f'Entry {i} is blank. ' for i in range(count))
                  + 'What is the capital of ')
        for kind, country, expected in (('fresh','France?', 'Paris'), ('edit','Japan?', 'Tokyo'),
                                        ('append','Japan? Just the name.', 'Tokyo'),
                                        ('repeat','Japan? Just the name.', 'Tokyo')):
            yield size, kind, prefix + country, expected
    for count in (8, 9, 10):
        yield 'sum', str(count), 'Calculate ' + ' + '.join(['1']*count) + '. Reply only with the total.', str(count)


def call(route, body=None):
    req = Request('http://127.0.0.1:18094/'+route, headers={'Content-Type':'application/json'},
                  data=json.dumps(body).encode() if body else None)
    with urlopen(req, timeout=32) as r:
        return json.load(r)


def measure(prompt, expected, fresh):
    body = dict(model='qwen4', messages=[dict(role='user', content=prompt)], temperature=0,
                presence_penalty=1.5, seed=1, cache_prompt=not fresh, max_tokens=24,
                chat_template_kwargs={'enable_thinking':False})
    start = time.monotonic()
    result = call('v1/chat/completions',body)
    wall = round((time.monotonic()-start)*1000, 1)
    choice, = result['choices']
    answer = choice['message']['content']
    timing = result['timings']
    return dict(ok=answer.strip()==expected, digest=sha256(answer.encode()).hexdigest(),
                stop=choice['finish_reason'], cached=timing['cache_n'], fresh=timing['prompt_n'],
                generated=timing['predicted_n'], prompt_ms=timing['prompt_ms'], wall_ms=wall)


def trial(index, arm, run=None):
    from ga1a_os.headless import configuration
    from ga1a_os import engine
    engine.verify(ROOT,weights=False)
    cmd, env = configuration(ROOT, 18094)
    router = ROOT/'router/r6'
    if arm == 'B':
        router = OUT/'candidate'
        verify(router/LIB, (router/'digest').read_text())
        env['LD_LIBRARY_PATH'] = str(router)+':'+env['LD_LIBRARY_PATH']
    log = OUT/f'{index}.log'
    with log.open('xb') as stream:
        p = sp.Popen(cmd,cwd=ROOT,env=env,stdout=stream,stderr=sp.STDOUT)
    try:
        for _ in range(155):
            if p.poll() is not None:
                raise RuntimeError('Isolated server exited')
            try:
                if call('health')['status']=='ok':
                    break
            except OSError:
                pass
            time.sleep(1)
        else:
            raise TimeoutError
        slot, = call('slots')
        maps = Path(f'/proc/{p.pid}/maps').read_text()
        if slot['is_processing'] or slot['n_ctx']!=32768 or not all(
                str(path.resolve()) in maps for path in [router/LIB, *[ROOT/k for k in engine.LIBRARIES if not k.endswith(LIB)]]):
            raise RuntimeError('Wrong trial libraries or slot')
        measure('Reply with the word bright.', 'bright', True)
        if run:
            run(index, arm)
        else:
            original_cases(index, arm)
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait(timeout=40)
    if run is None and log.read_bytes().count(b'qwen4_route=coding') < 16:
        raise ValueError('Check router dispatch')


def original_cases(index, arm):
    with (OUT/'rows.jsonl').open('a') as results:
        for size, kind, prompt, expected in cases():
            row = measure(prompt,expected,kind=='fresh' or kind=='8')
            results.write(json.dumps(dict(index=index,arm=arm,size=size,kind=kind,**row))+'\n')
            results.flush()
            if size != 'sum' and (not row['ok'] or row['stop']!='stop'):
                raise ValueError('Incorrect or incomplete answer: '+size+' '+kind)


if __name__ == '__main__':
    if Path.cwd()!=ROOT or OUT.parent != ROOT or not OUT.name.startswith('prefix87-'):
        sys.exit('Use a fresh trial directory under the device runtime')
    sys.path.insert(0, str(Path.home()/'.local/share/ga1a-os/current'))
    build()
    for i, arm in enumerate('ABBAAB'):
        print('starting',i,arm,flush=True)
        trial(i,arm)
        print('complete',i,arm,flush=True)
