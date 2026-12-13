"""Independent expected values and import tracing. Never deployed to the board."""
import ast
import re

from quality.projects39.tasks import TASKS

VALUES = [(5,12),(6,13),(12,13),(4000,5),(9,5),(31,7),(-6,47),(8,3),(9,15),(8,7),
          (6,4),(120,3),(2048,10),(6,11),(375,18),(7,2),(12,5),(9,90),(15,4),(30,15)]


def owners(i):
    pkg, request, _ = TASKS[i]
    parts = re.split(r'^--- (\S+)\n',request,flags=re.M)
    files = dict(zip(parts[1::2],parts[2::2],strict=True))
    def deps(path):
        return [f'{pkg}/{n.module}.py' for n in ast.parse(files[path]).body if isinstance(n,ast.ImportFrom)]
    entry = re.search(r'path for (\S+\.py) run',request)[1]
    caller, = deps(entry)
    return deps(caller)


def expected(i):
    return dict(zip(owners(i),VALUES[i],strict=True))
