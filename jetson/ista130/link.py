"""Reproduce the pinned shortlist link, then change only the private context object."""
import hashlib
from pathlib import Path
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE/'full'
BASE = ROOT/'coding-build/shortlist'
REPO = ROOT/'llama.cpp'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'
CONTEXT = '69262751892e833ebd5445037428c937097e55dd6710b8b6a5e598e891e7e9d4'
HEADER = '671d765da03050570be11e5920c11a642ba936b826fe5a2e8ea009103d4187d7'
ENGINE = 'c88fa6ded1c122464a54466256d04aefb374377e51e147a18eb91e21926a67b5'
COMMANDS = '0ffed504db6b1d07bf2fb120da3eaeea29aa549f17df40abee6006b632071044'
OBJECTS = 'fb16815348058d54851bd82c2d82e19c254575957987e447ef0254ed3d9da1b4'
EXISTING = {
    'Unity/unity_10_cxx.cxx.o': (ROOT/'mixed/mixed.o','0338d74f2296bf8850fab929760bb84b126fc0f762f6c9a5cd79099b84006599'),
    'Unity/unity_2_cxx.cxx.o': (BASE/'unity_2_cxx.cxx.o','c6fad5c5d6528ef0ebc29e9b4177884207b5d5fc6f9c15b046ab85079813cff0'),
    'llama-sampler.cpp.o': (BASE/'llama-sampler.cpp.o','ae160f8bb666295d10f15d1308f4bd512982f114daa84ee21149a04044f979de'),
}


def require(ok, label):
    if not ok:
        raise ValueError('Requalify '+label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, pin):
    require(digest(path.read_bytes())==pin, path.name)


def patch(src):
    require(digest(src.encode())==CONTEXT,'context')
    def insert(anchor, code, *, after=False):
        nonlocal src
        require(src.count(anchor)==1, 'context anchor')
        src = src.replace(anchor,anchor+code if after else code+anchor)
    insert('llama_context::~llama_context() {', (HERE/'cache.inc').read_text()+'\n')
    insert('    // the MoE cache reads its counters from the devices',
           '    discard130(this);\n')
    insert('    gf_res_reserve->set_max_nodes(max_nodes);','    discard130(this);\n')
    insert('        // reset the previous graph results to make sure that they won',
           '        discard130(this);\n')
    insert('    // when the scheduler is reset, we cannot reuse old graphs',
           '    discard130(this);\n')
    insert('    // ordering for the layer input device buffer\n',(HERE/'activate.inc').read_text()+'\n')
    call = '        const auto * res = process_ubatch(ubatch, ctx_type_to_graph_type(cparams.ctx_type), mctx.get(), status);'
    insert(call,'        const auto before130 = n_reused;\n')
    insert(call, r'''
        if (draft130 && res) {
            ++draft130->attempts;
            if (before130 != n_reused) ++draft130->hits;
        }
''',after=True)
    return src


def build():
    work = REPO/'build'
    require(subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()==PIN,'revision')
    subprocess.run(['git','diff','--quiet','HEAD','--','src'],cwd=REPO,check=True)
    checked(REPO/'src/llama-context.h',HEADER)
    checked(BASE/'libllama.so.1',ENGINE)
    source = patch((REPO/'src/llama-context.cpp').read_text())
    ninja, = [s.split('=',1)[1] for s in (work/'CMakeCache.txt').read_text().splitlines()
              if s.startswith('CMAKE_MAKE_PROGRAM:FILEPATH=')]
    commands = subprocess.check_output([ninja,'-t','commands','llama'],cwd=work,text=True).splitlines()
    cc, = [s for s in commands if s.endswith(' -c '+str(REPO/'src/llama-context.cpp'))]
    ld, = [s for s in commands if ' -shared ' in s and ' -o bin/libllama.so.' in s]
    require(digest((cc+'\n'+ld+'\n').encode())==COMMANDS,'commands')
    compile_args = shlex.split(cc)
    link = shlex.split(ld.removeprefix(': && ').removesuffix(' && :'))
    require(digest(b''.join(hashlib.sha256((work/name).read_bytes()).digest()
                             for name in link if name.endswith('.o')))==OBJECTS,'link inputs')
    prefix = 'src/CMakeFiles/llama.dir/'
    for key,(path,pin) in EXISTING.items():
        checked(path,pin)
        link[link.index(prefix+key)] = str(path)
    OUT.mkdir(mode=0o700)
    target = OUT/'libllama.so.1'
    link[link.index('-o')+1] = str(OUT/'control.so')
    subprocess.run(link,cwd=work,check=True)
    checked(OUT/'control.so',ENGINE)
    (OUT/'context.cpp').write_text(source)
    subprocess.run(compile_args[:compile_args.index('-MD')]+['-o',OUT/'context.o','-c',OUT/'context.cpp'],
                   cwd=work,check=True)
    link[link.index(prefix+'llama-context.cpp.o')] = str(OUT/'context.o')
    link[link.index('-o')+1] = str(target)
    subprocess.run(link,cwd=work,check=True)
    files = ['control.so','context.cpp','context.o','libllama.so.1']
    (OUT/'qualification.txt').write_text(subprocess.check_output(['sha256sum',*files],cwd=OUT,text=True))


if __name__=='__main__':
    build()
