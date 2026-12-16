"""Export or verify the private down72 CUDA recipe. Never execute its arguments."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shlex
import stat
import subprocess
import tempfile

PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'
DOWN = 'dot-experiment/down72/full/'
STRIPE = 'dot-experiment/verify13/combined/'
STOCK = 'llama.cpp/build/'
SOURCES = {
    DOWN+'packed.cuh': '5040bac6b16407b4b2647d80552bc70a94889f5eace66a97ff090635245e3e38',
    DOWN+'tile.cuh': 'bc2e3859d4eeed2a5954d457b17312dd0927d928d571d86eeaf27bb62132ab54',
    DOWN+'mmvq.cu': '5a9354eab364e5ad159ce732bf1d35f518169aa07943437f22d9cb3dd4d24571',
    STRIPE+'single.cuh': 'a67df6698928ab0b2425ec83cea047c10c80f9403d55ed074ee918c38dcc2874',
    STRIPE+'stripe.cuh': 'ba3af88962a8cb86c359a7dbaaaf38687ed84520e0049c3539d73d8b54174d36',
    STRIPE+'mmq-few.cu': 'a815362c27e5a976930ea82a5adb1cfaeba18f6cf4d87e59b88b58cd9bea55bc',
}
EXTERNAL = {
    DOWN+'mmvq.o': '0ad81d965f527cb7246705ef613a5b453de87f399b39da698ed50f876289cacc',
    DOWN+'candidate.so': 'af34ea4c6195b0c4324d7299451df030feb53d8bf600cd524b8a55860b0f3b06',
    STRIPE+'mmq-few.o': '47dc31d4689f58b32dd97d0434b69ca407e20fe318dbce1af87ddd6b8d90db87',
    'llama.cpp/ggml/src/ggml-cuda/common.cuh': '7e5cfb8e8f49c554986ad51ea06a68ff11d0c9aec625d516d516d5817e23a63c',
}
COMMANDS = {
    DOWN+'commands.txt': 'abb5b1f3668ead26bfdcacd3c1c45537b95155c3384310d9fb18b06effb76992',
    STRIPE+'commands.txt': 'eb065f00896abf6aac3459d6ba6229b868b10f08a853c3cbb061728f55f6b012',
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def regular(root, name):
    path = root / name
    require(path.resolve() == path and path.is_file(), 'Missing or linked build input')
    return path


def checked(root, name, expected):
    data = regular(root, name).read_bytes()
    require(sha256(data).hexdigest() == expected, 'Changed ' + name)
    return data


def digest(path):
    h = sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024**2), b''):
            h.update(chunk)
    return h.hexdigest()


def recipe(root):
    pin = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root/'llama.cpp',
                                  stderr=subprocess.DEVNULL, text=True).strip()
    require(pin == PIN, 'Wrong llama.cpp revision')
    for name, expected in EXTERNAL.items():
        require(digest(regular(root, name)) == expected, 'Changed ' + name)
    steps = []
    for folder, stem in ((STRIPE, 'mmq-few'), (DOWN, 'mmvq')):
        name = folder + 'commands.txt'
        lines = checked(root, name, COMMANDS[name]).decode().splitlines()
        compile_argv, link = map(shlex.split, lines)
        require(compile_argv[-4:] == ['-c', stem+'.cu', '-o', stem+'.o']
                and '-DGGML_CUDA_USE_GRAPHS' in compile_argv
                and any('sm_87' in arg for arg in compile_argv), 'Unexpected CUDA flags')
        steps.append(dict(cwd=folder, argv=compile_argv))
    # Only the final link is used. The earlier link points at an obsolete kernel.
    objects = [arg for arg in link if arg.endswith('.o')]
    require(len(objects) == 153 and not any(arg.startswith('@') for arg in link)
            and link.count('-o') == 1 and link[link.index('-o')+1] == str(root/DOWN/'candidate.so'),
            'Unexpected down72 link')
    stock = {}
    for arg in objects:
        require(Path(arg).is_relative_to(root), 'External object path')
        name = str(Path(arg).relative_to(root))
        if name in (DOWN+'mmvq.o', STRIPE+'mmq-few.o'):
            continue
        require(name.startswith(STOCK) and '..' not in Path(name).parts, 'Unknown object path')
        stock[name] = digest(regular(root, name))
    require(len(stock) == 151 and all(objects.count(str(root/name)) == 1
            for name in (DOWN+'mmvq.o', STRIPE+'mmq-few.o')), 'Unexpected object inventory')
    steps.append(dict(cwd=DOWN, argv=link))
    for step in steps:
        step['argv'] = [arg.replace(str(root)+'/', '$RUNTIME/') for arg in step['argv']]
        private_roots = ('home', 'Users', 'Volumes', 'mnt', 'var/folders')
        require(not any(f'/{part}/' in arg for arg in step['argv'] for part in private_roots),
                'Unmapped private path')
    return dict(upstream=PIN, source_sha256=SOURCES, reference_sha256=EXTERNAL,
                commands_sha256=COMMANDS, stock_objects_sha256=stock, steps=steps)


def verify(folder, expected):
    require(not folder.is_symlink(), 'Unexpected linked directory')
    folder = folder.resolve(strict=True)
    allowed = {Path(name) for name in SOURCES} | {Path('recipe.json')}
    dirs = {p for name in allowed for p in name.parents}
    for d in sorted(dirs):
        info = (folder/d).lstat()
        require(info.st_uid == os.getuid() and info.st_mode == stat.S_IFDIR | 0o700,
                'Expected private recipe directory')
    seen = {p.relative_to(folder) for d in dirs for p in (folder/d).iterdir()}
    require(seen == allowed | (dirs - {Path('.')}), 'Unexpected recipe contents')
    for name in allowed:
        info = (folder/name).lstat()
        require(info.st_uid == os.getuid() and info.st_mode == stat.S_IFREG | 0o600
                and info.st_nlink == 1, 'Expected private recipe file')
    data = json.loads(checked(folder, 'recipe.json', expected))
    require(data['upstream'] == PIN and data['source_sha256'] == SOURCES
            and data['reference_sha256'] == EXTERNAL and data['commands_sha256'] == COMMANDS
            and len(data['stock_objects_sha256']) == 151 and len(data['steps']) == 3,
            'Unexpected recipe inventory')
    for name, digest_hex in SOURCES.items():
        checked(folder, name, digest_hex)
    return dict(sources=len(SOURCES), stock_objects=151, steps=3, recipe_sha256=expected)


def export(root, dest):
    root = root.resolve(strict=True)
    require(not os.path.lexists(dest) and not any((p/'.git').exists() for p in dest.resolve().parents),
            'Choose a new directory outside Git')
    data = json.dumps(recipe(root), sort_keys=True, indent=2).encode() + b'\n'
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        staged = Path(temp) / 'recipe'
        for name in [*SOURCES, 'recipe.json']:
            payload = data if name == 'recipe.json' else checked(root, name, SOURCES[name])
            file = staged / name
            for d in reversed(Path(name).parents):
                (staged/d).mkdir(mode=0o700, exist_ok=True)
            with file.open('xb') as out:
                os.fchmod(out.fileno(), 0o600)
                out.write(payload)
        result = verify(staged, sha256(data).hexdigest())
        dest.mkdir(mode=0o700)
        staged.rename(dest)
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest='action', required=True)
    create = commands.add_parser('export')
    create.add_argument('--runtime', type=Path, required=True)
    check = commands.add_parser('verify')
    check.add_argument('--sha256', required=True)
    for sub in (create, check):
        sub.add_argument('folder', type=Path)
    args = cli.parse_args()
    try:
        require(os.geteuid() != 0, 'Run as the owner')
        result = export(args.runtime, args.folder) if args.action == 'export' else verify(args.folder, args.sha256)
        print(json.dumps(result))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        cli.error(str(exc) if isinstance(exc, ValueError) else 'Check recipe files and prerequisites')
