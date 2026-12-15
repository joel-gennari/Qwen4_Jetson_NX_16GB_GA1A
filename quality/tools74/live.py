"""Use the existing guarded comparison protocol on a qualified idle boost72."""
import json
from pathlib import Path

from quality.adaptive47.prepare import stage, manifest
from quality.design48.bench import checked
from quality.loop51 import batch


def prepare(work, jobs):
    stage(work, jobs)
    launcher = work/'run'
    original = launcher.read_text()
    if original.count('boost.sha256') != 4 or original.count('profile.boost') != 1:
        raise ValueError('Review the original guard')
    launcher.write_text(original.replace('boost.sha256', 'boost72.sha256')
                        .replace('profile.boost', 'profile.boost72'))
    (work/'boost.sha256').unlink()
    (work/'boost72.sha256').write_bytes(Path('jetson/boost72.sha256').read_bytes())
    manifest(work)


def run(work, jobs):
    work = work.resolve()
    if Path(__file__).resolve().parents[2] in work.parents:
        raise ValueError('Use a private directory outside the checkout')
    if not work.exists():
        prepare(work, jobs)
    if work.stat().st_mode & 0o077:
        raise ValueError('Use an owner-only directory')
    if json.loads((work/'jobs.json').read_text()) != jobs:
        raise ValueError('Frozen requests differ')
    if not (work/'exit').exists():
        batch.launch(work)
    batch.collect(work)
    return checked(work, jobs)
