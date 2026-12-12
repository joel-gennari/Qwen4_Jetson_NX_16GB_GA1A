import json
from coding import TASKS,FRESH
from bench import generate
for case in [TASKS[0],TASKS[2],FRESH[0]]:
    print(json.dumps(generate(18094,case,0)),flush=True)
