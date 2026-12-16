"""Private migration of a verified engine. No download, build, boot or service changes."""
from hashlib import sha256
from pathlib import Path
import os
import re
import shutil
import tempfile

HERE = Path(__file__).resolve().parent
BIN = 'llama.cpp/build/bin/'
LIBRARIES = ('dot-experiment/down72/full/libggml-cuda.so.1', 'tune/compact/libllama-common.so.1',
             'router/r6/libllama-server-impl.so', 'coding-build/shortlist/libllama.so.1')
PREVIEW = 'router/r88/libllama-server-impl.so'
PREVIEW_SHA = '827610cccec259398b11feb38ae3eb925ca2a3e66e4b0a55819273a5baa33ea6'
ORIGINAL_LAUNCHER = '4d0be94ec797f028a6b0865fabcc99a82af354ab1a24fe7aaca316c2e1520f07'
LINKS = {BIN + 'lib' + name + '.so.1': 'lib' + name + suffix for name, suffix in (
    ('ggml', '.so.1.2.0'), ('ggml-base', '.so.1.2.0'), ('ggml-cpu', '.so.1.2.0'),
    ('mtmd', '.so.1.1.1'), ('ggml-cuda', '.so.1.2.0'), ('llama', '.so.1.1.1'),
    ('llama-common', '.so.1.1.1'))}


def inventory():
    """Read pinned inventory when installed, construct it only in a source checkout."""
    frozen = HERE / 'runtime.sha256'
    if frozen.exists():
        return frozen.read_bytes()
    from ga1a_os import stage as preflight
    controls = preflight.controls()
    return controls['required.sha256'] + b''.join(
        f'{sha256(data).hexdigest()}  {name[7:]}\n'.encode()
        for name, data in sorted(controls.items()) if name.startswith('engine/'))


def entries():
    files = {}
    for line in inventory().decode().splitlines():
        digest, name = line.split('  ', 1)
        path = Path(name)
        if (not re.fullmatch('[0-9a-f]{64}', digest) or path.is_absolute()
                or '..' in path.parts or not path.parts or str(path) != name or name in files):
            raise ValueError('Invalid engine inventory')
        files[name] = digest
    if len(files) != 25 or not set(LIBRARIES).issubset(files):
        raise ValueError('Incomplete engine inventory')
    return files


def digest(path):
    h = sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(4 * 1024**2), b''):
            h.update(chunk)
    return h.hexdigest()


def libraries(root, port):
    """Only the serving slot may use the separately qualified optional router."""
    path = root / PREVIEW
    if port != 8094 or not path.parent.is_dir():
        return LIBRARIES
    if (path.is_symlink() or path.parent.is_symlink() or not path.is_file()
            or not path.resolve().is_relative_to(root.resolve()) or digest(path) != PREVIEW_SHA):
        raise ValueError('Unverified live preview router')
    return (*LIBRARIES[:2], PREVIEW, *LIBRARIES[3:])


def verify(root, *, weights=True):
    root = root.resolve(strict=True)
    original = libraries(root, 8094) == LIBRARIES
    for name, expected in entries().items():
        path = root / name
        if not path.resolve().is_relative_to(root) or not path.is_file():
            raise ValueError('Missing or external engine file ' + name)
        if not weights and name.startswith('models/'):
            continue
        actual = digest(path)
        # Existing r6 installations can upgrade the terminal independently.
        if name == 'qwen4' and original and actual == ORIGINAL_LAUNCHER:
            continue
        if actual != expected:
            raise ValueError('Engine hash mismatch ' + name)
    for name, dest in LINKS.items():
        link = root / name
        if not link.is_symlink() or link.resolve(strict=True) != link.with_name(dest).resolve(strict=True):
            raise ValueError('Invalid engine link ' + name)
    for name in ('serve', 'qwen4', BIN + 'llama-server'):
        if not os.access(root / name, os.X_OK):
            raise ValueError('Missing executable permission ' + name)


def stage(source, dest):
    """Copy only pinned files from an owner-supplied runtime. Never copy logs or keys."""
    source = source.resolve(strict=True)
    dest = dest.absolute()
    if dest.exists() or dest.is_symlink() or dest.resolve().is_relative_to(source):
        raise ValueError('Use a new destination outside the runtime')
    if any((folder/'.git').exists() for folder in (dest.resolve(), *dest.resolve().parents)):
        raise ValueError('Keep private binaries and weights outside Git')
    verify(source)
    files = entries()
    required = sum((source / name).stat().st_size for name in files)
    if shutil.disk_usage(dest.parent).free < required + 2 * 1024**3:
        raise ValueError('Insufficient space for engine and 2 GiB reserve')
    with tempfile.TemporaryDirectory(dir=dest.parent) as work:
        candidate = Path(work) / 'runtime'
        candidate.mkdir(mode=0o700)
        for name in files:
            target = candidate / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
            target.chmod(0o700 if name in ('serve', 'qwen4', BIN+'llama-server') else 0o600)
        for name, dest_name in LINKS.items():
            (candidate / name).symlink_to(dest_name)
        (candidate / 'runs').mkdir(mode=0o700)
        verify(candidate)
        # Publish inside an exclusively reserved, private parent.
        dest.mkdir(mode=0o700)
        try:
            candidate.rename(dest / 'runtime')
        except BaseException:
            dest.rmdir()
            raise
    return dest / 'runtime'
