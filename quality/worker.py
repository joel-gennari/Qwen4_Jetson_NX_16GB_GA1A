"""Trusted grader entry point. Launched only by grade.py within sandbox-exec."""
import ast
import builtins
from collections import deque, defaultdict
import json
import resource
import sys
resource.setrlimit(resource.RLIMIT_CPU,(2,2))
resource.setrlimit(resource.RLIMIT_FSIZE,(0,0))
sys.setrecursionlimit(500)
safe={k:getattr(builtins,k) for k in """
abs all any bool chr dict divmod enumerate filter float frozenset int isinstance len list
map max min next ord pow range reversed round set slice sorted str sum tuple zip iter
""".split()}
methods=set("""add append bit_count clear copy count difference discard endswith extend find get
index insert intersection isalpha isdigit items join keys lower pop remove reverse setdefault
sort split startswith strip union update upper values""".split())

class ReviewedTools(ast.NodeTransformer):
    # Post hoc diagnostic. Replace only two reviewed imports with prebound types.
    def visit_ImportFrom(self,node):
        if node.module=='collections' and not node.level and all(
                x.name in {'deque','defaultdict'} and not x.asname for x in node.names):
            return ast.copy_location(ast.Pass(),node)
        return node

def validate(src,name,collections_check):
    tree=ast.parse(src)
    if collections_check: tree=ReviewedTools().visit(tree)
    if len(tree.body)!=1 or not isinstance(tree.body[0],ast.FunctionDef) or tree.body[0].name!=name:
        return 'signature'
    for node in ast.walk(tree):
        if isinstance(node,(ast.Import,ast.ImportFrom,ast.Global,ast.Nonlocal,ast.ClassDef,
                            ast.With,ast.AsyncFunctionDef,ast.Raise,ast.Try,ast.Yield)):
            return 'unsupported'
        if isinstance(node,ast.Attribute) and (node.attr not in methods or not isinstance(node.ctx,ast.Load)):
            return 'unsupported'
        if isinstance(node,ast.Name) and (node.id.startswith('_'+'_') or node.id in
                ['open','input','exec','eval','compile','globals','locals','getattr','setattr','vars','breakpoint']):
            return 'unsupported'
        if isinstance(node,ast.FunctionDef) and node.decorator_list:
            return 'unsupported'
    return compile(tree,'<candidate>','exec')

def score(name,src,cases,collections_check,islower_check=False):
    # One reviewed diagnostic per sandbox process, never a caller-supplied method list.
    if islower_check is True: methods.add('islower')
    if collections_check: safe.update(deque=deque,defaultdict=defaultdict)
    try: code=validate(src,name,collections_check)
    except (SyntaxError,ValueError,RecursionError): return ['parse']*len(cases)
    if isinstance(code,str): return [code]*len(cases)
    results=[]
    for args,expected in cases:
        before=json.dumps(args)
        try:
            ns={'__builtins__':safe.copy()}
            exec(code,ns)
            got=ns[name](*args)
            if json.dumps(args)!=before: value='mutated'
            elif type(got) is type(expected) and got==expected: value='pass'
            else: value='wrong'
        except Exception as ex: value=type(ex).__name__
        results.append(value)
    return results

print(json.dumps(score(*json.load(sys.stdin))))
