"""Bounded, local counterexamples. No tools, code execution, imports from user text or file access."""
import ast
import inspect
import json
import operator
import re

_JSON = re.compile(r'(?:^|[.!?])\s*(?:return|output|respond with) only (?:a )?json object\b', re.I)
_KEYS = re.compile(r'with exactly these keys: ([\w./-]+(?:, *[\w./-]+)*)\.?$', re.I | re.ASCII)
_TESTS = re.compile(r'\bkeep (?:the )?(?:supplied |existing )?tests passing\b', re.I)
_FENCE = re.compile(r'```(?:python|py)?[ \t]*\r?\n(.*)\r?\n```', re.S | re.I)
_ARITHMETIC = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
               ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
_COMPARE = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
            ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}


def _finding(title, evidence, suggestion):
    return dict(title=title, evidence=evidence, suggestion=suggestion)


def _json_check(instruction, answer):
    if answer.count('[')+answer.count('{')>128:
        return
    def invalid_constant(_):
        raise ValueError
    try:
        obj = json.loads(answer, parse_constant=invalid_constant, parse_int=str)
    except json.JSONDecodeError as error:
        return _finding('JSON format mismatch',
                        f'The request requires only a JSON object. Parsing failed on line {error.lineno}, '
                        f'column {error.colno}.', 'Check for extra prose, Markdown or invalid punctuation.')
    if not isinstance(obj, dict):
        return _finding('JSON format mismatch', 'The requested JSON object has a different top-level type.',
                        'Return one object enclosed in braces.')
    keys = _KEYS.fullmatch(instruction.strip())
    if keys:
        required = {s.strip() for s in keys[1].removesuffix('.').split(',')}
        missing = required - obj.keys()
        extra = obj.keys() - required
        if missing or extra:
            detail = f'Missing key {min(missing)[:90]}.' if missing else f'{len(extra)} unexpected key(s).'
            return _finding('JSON keys differ', detail, 'Compare the returned keys with the exact requested list.')


def _integer(node):
    if isinstance(node, ast.Constant) and type(node.value) is int and node.value.bit_length() <= 63:
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_integer(node.operand)
    raise ValueError


def _number(expr, values):
    """Fold a small integer expression. Only built-in integers can reach these operations."""
    if isinstance(expr, ast.Name):
        return values[expr.id]
    if isinstance(expr, ast.BinOp) and type(expr.op) in _ARITHMETIC:
        result = _ARITHMETIC[type(expr.op)](_number(expr.left, values), _number(expr.right, values))
        if result.bit_length() <= 63:
            return result
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.USub):
        return -_number(expr.operand, values)
    if isinstance(expr, ast.IfExp) and isinstance(expr.test, ast.Compare) and len(expr.test.ops) == 1:
        test = expr.test
        check = _COMPARE[type(test.ops[0])]
        choice = check(_number(test.left, values), _number(test.comparators[0], values))
        return _number(expr.body if choice else expr.orelse, values)
    return _integer(expr)


def _signature(args):
    # Build a description of the interface without importing or calling the function.
    p = inspect.Parameter
    positional = args.posonlyargs + args.args
    defaults = [None]*(len(positional)-len(args.defaults)) + args.defaults
    params = []
    for i, (arg, default) in enumerate(zip(positional, defaults)):
        kind = p.POSITIONAL_ONLY if i < len(args.posonlyargs) else p.POSITIONAL_OR_KEYWORD
        params.append(p(arg.arg, kind, default=p.empty if default is None else _integer(default)))
    for arg, default in zip(args.kwonlyargs, args.kw_defaults):
        params.append(p(arg.arg, p.KEYWORD_ONLY, default=p.empty if default is None else _integer(default)))
    return inspect.Signature(params)


def _examples(text, name):
    # Accept standalone one-line assertions only. Avoid tracing Python control flow.
    budget = 20
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith('assert ') or len(line)>256 or name not in line:
            continue
        if not budget:
            break
        budget -= 1
        try:
            statement, = ast.parse(line).body
            if not isinstance(statement, ast.Assert):
                continue
            test = statement.test
            if not (isinstance(test, ast.Compare) and len(test.ops)==1 and isinstance(test.ops[0], ast.Eq)):
                continue
            call = test.left
            if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == name):
                continue
            args = [_integer(a) for a in call.args]
            kwargs = {k.arg: _integer(k.value) for k in call.keywords}
            if None in kwargs or len(kwargs)!=len(call.keywords):
                continue
            yield args, kwargs, _integer(test.comparators[0])
        except (SyntaxError, ValueError):
            continue


def _python_check(text, answer):
    block = _FENCE.fullmatch(answer)
    source = block[1] if block else answer
    # Bound parser input, including pathological long chains of operators.
    if len(source)>4096 or sum(not c.isalnum() and not c.isspace() for c in source)>256:
        return
    fn, = ast.parse(source).body
    if not (isinstance(fn, ast.FunctionDef) and fn.name.isascii() and len(fn.name)<=64):
        return
    if fn.decorator_list or fn.args.vararg or fn.args.kwarg:
        return
    signature = _signature(fn.args)
    first = None
    for args, kwargs, expected in _examples(text, fn.name):
        literal = ', '.join([str(n) for n in args]+[f'{k}={v}' for k,v in kwargs.items()])
        call = f'{fn.name}({literal})'
        if not call.isascii() or len(call)>140:
            continue
        try:
            bound = signature.bind(*args, **kwargs)
        except TypeError:
            return _finding('Caller mismatch', f'The supplied call {call} does not fit the proposed signature.',
                            'Compare positional and named arguments with the original caller.')
        if len(fn.body)!=1 or not isinstance(fn.body[0],ast.Return):
            continue
        try:
            bound.apply_defaults()
            derived = _number(fn.body[0].value, bound.arguments)
        except (ValueError, ArithmeticError, KeyError):
            continue
        if expected!=derived and not first:
            first = _finding('Example does not match',
                             f'The assertion expects {call} to equal {expected}. '
                             f'Substituting into the return expression gives {derived}.',
                             'Check this example against the intended rule before changing the function.')
    return first


def inspect_answer(question: str, answer: str, context: str=''):
    """Return a single evidence card or None. Silence is inconclusive."""
    if not all(isinstance(s,str) for s in (question,answer,context)):
        return
    if len(question)>20000 or len(context)>110000 or len(answer)>16000 or not answer.strip():
        return
    try:
        requirement = _JSON.search(question)
        if requirement:
            return _json_check(question[requirement.end():], answer.strip())
        examples = question
        if _TESTS.search(question):
            examples += '\n'+context
        if 'assert ' in examples:
            return _python_check(examples, answer.strip())
    except (ValueError, SyntaxError, RecursionError, OverflowError):
        return
