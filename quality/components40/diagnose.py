"""Post-hoc replay of helper requests only. Inspect inert syntax, never execute."""
import ast
import json
import secrets
import threading
import editor
import shared_work
from pilot import CASES, exact


def compare(helper, target):
    if not helper:
        return 'unavailable'
    if exact(helper,target):
        return 'exact'
    fn, = ast.parse(helper).body
    if len(fn.body)==2:
        assignment,ret = fn.body
        if (isinstance(assignment,ast.Assign) and len(assignment.targets)==1 and
                isinstance(assignment.targets[0],ast.Name) and isinstance(ret,ast.Return) and
                isinstance(ret.value,ast.Name) and assignment.targets[0].id==ret.value.id):
            fn.body = [ast.Return(value=assignment.value)]
            if exact(ast.unparse(fn),target):
                return 'exact after inlining one assignment'
    expr = ast.parse(target).body[0].body[-1].value
    actual = fn.body[-1].value
    if len(fn.body)==1 and isinstance(actual,ast.BinOp) and isinstance(actual.op,ast.Mult):
        actual.left,actual.right = actual.right,actual.left
        if ast.dump(actual)==ast.dump(expr):
            return 'swapped factors'
    return 'other ' + ','.join(type(n).__name__ for n in ast.walk(fn))


if __name__=='__main__':
    with editor.serve(secrets.token_urlsafe(32),model_port=18097) as http:
        for i in (0,2):
            name, line, _, _, _, target, _ = CASES[i]
            path, = shared_work.paths(line)
            work = shared_work.candidate(line,path,(), '')
            code = shared_work.prepare(work,http.engine.post,threading.Event())
            print(json.dumps(dict(case=name,shape=compare(code,target))))
