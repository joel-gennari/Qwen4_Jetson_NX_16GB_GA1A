"""Disposable CPU snapshots for synthetic helper.py / client.py repairs."""
from dataclasses import dataclass
from statistics import median
from time import perf_counter_ns

from quality.ista110.repairs import HOLDOUT


@dataclass(frozen=True, slots=True)
class Project:
    helper: bytes
    caller: bytes
    unchanged: bytes = b''

    def __post_init__(self):
        for data, limit in ((self.helper, 16384), (self.caller, 16384), (self.unchanged, 2**20)):
            if type(data) is not bytes or len(data) > limit:
                raise ValueError('Expected bounded immutable bytes')

    @classmethod
    def original(cls, case, padding=b''):
        return cls(case.broken.encode(), case.caller.encode(), padding)

    def fork(self, replacements, *, copy_all=False):
        if not 1 <= len(replacements) <= 3:
            raise ValueError('Expected one to three alternatives')
        children = []
        for helper in replacements:
            base = self
            if copy_all:
                base = Project(*(memoryview(part).tobytes()
                                 for part in (self.helper, self.caller, self.unchanged)))
            children.append(Project(helper, base.caller, base.unchanged))
        return tuple(children)


def benchmark():
    case = HOLDOUT[0]
    edits = tuple((case.signature + '\n    return ' + str(i)).encode() for i in range(3))
    result = {}
    for size in (0, 2**20):
        base = Project.original(case, b'x' * size)
        original = Project.original(case, b'x' * size)
        expected = base.fork(edits, copy_all=True)
        times = {'full': [], 'shared': []}
        cycles = 50 if size else 1000
        for pair in range(11):  # First pair warms both paths.
            for mode in list(times)[::1 if pair % 2 else -1]:
                start = perf_counter_ns()
                for _ in range(cycles):
                    children = base.fork(edits, copy_all=mode == 'full')
                    if tuple(child.helper for child in children) != edits:
                        raise ValueError('Sibling contamination')
                    del children
                elapsed = perf_counter_ns() - start
                if pair:
                    times[mode].append(round(elapsed / cycles / 1000, 3))
                if base != original or base.fork(edits, copy_all=mode == 'full') != expected:
                    raise ValueError('Parent or content mismatch')
        result[str(size)] = dict(cycles=cycles, paired_us=times,
                                 median_us={k: median(v) for k, v in times.items()},
                                 unchanged_bytes_shared=3 * (size + len(base.caller)))
    return result
