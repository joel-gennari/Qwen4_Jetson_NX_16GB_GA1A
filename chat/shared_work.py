"""Private preparation for a single clarification. No filesystem or tool access."""
import ast
from dataclasses import dataclass
import json
import re

import early

PATH = re.compile(r'(?<![\w./\\:-])(?:[\w-]+/){0,12}[\w-]+(?:\.[\w-]+)*\.(?:py|tsx?|jsx?|rs|go|java|css|html|json|cpp|c|h|swift)(?![\w/\\-])', re.ASCII)
SIGNATURE = re.compile(r'\b([a-zA-Z]\w*)\(([a-zA-Z]\w*(?:,\s*[a-zA-Z]\w*)*)\)', re.ASCII)
SUFFIX = (' For this project, name the files needed in Plan. End that same line with '
          '| Shared: path for one new independent Python function file required unchanged '
          'under every choice, or | Shared: NONE. Use only supplied relative paths.')


def paths(text):
    return [p for p in PATH.findall(text) if len(p) <= 120 and
            not re.search(r'secret|credential|password|private[_-]?key', p, re.I)]


def dependencies(task, excerpts=()):
    """Follow explicit relative imports in supplied Python snapshots, never open a path."""
    header, *parts = re.split(r'^--- ([^\n]{1,120})\n', task, flags=re.M)
    files = dict(zip(parts[::2], parts[1::2]))
    if len(files) != len(parts)//2:
        return ()
    for row in excerpts:
        if row['path'] in files:
            return ()
        files[row['path']] = row['text']
    roots = list(dict.fromkeys(p for p in paths(header) if p in files))
    if len(roots) != 1:
        return ()
    order = []
    def visit(path):
        if path in order or len(order) >= 12:
            return
        order.append(path)
        parent = path.rpartition('/')[0]
        for name in re.findall(r'^from \.([A-Za-z]\w*) import ', files[path], re.M):
            child = (parent+'/' if parent else '') + name+'.py'
            if child in files and child in paths(child):
                visit(child)
    visit(roots[0])
    return tuple(order) if len(order)>1 else ()


@dataclass(frozen=True)
class Component:
    path: str
    requirement: str
    name: str
    args: tuple
    decision: str


def candidate(task, selected, existing, decision):
    # Only a self-contained creation request, outside pasted files and code fences.
    header = re.split(r'^--- |^```', task, maxsplit=1, flags=re.M)[0]
    if not selected.endswith('.py') or selected in existing or selected in decision:
        return
    # Some Cline clients flatten line breaks. Keep the exact source sentence.
    lines = [s.strip() for s in re.split(r'\n|(?<=[.!?]) +', header) if selected in s]
    if len(lines) != 1:
        return
    line = lines[0]
    match = SIGNATURE.search(line)
    if (len(line)>360 or paths(line)!=[selected] or not match or
            not re.search(r'\b(create|add|new)\b', line, re.I) or
            re.search(r'\b(either|or|unless|depending|instead|option|maybe|import)\b|[<>?;]', line, re.I)):
        return
    name, args = match.groups()
    args = tuple(a.strip() for a in args.split(','))
    if len(set(args))!=len(args) or re.search(r'\b'+name+r'\b', decision, re.I):
        return
    return Component(selected, line, name, args, decision)


def instruction(task, existing=(), inventory=''):
    known = list(dict.fromkeys(paths(task) + paths(inventory)))[:32]
    for path in existing:
        if path not in known and paths(path)==[path]:
            known.append(path)
    if len(known)<2:
        return ''
    # Cline supplies names only. Never request the files or copy editor metadata.
    extra = [p for p in known if p not in task and p not in existing]
    suffix = ' For this project, name the files needed in Plan.'
    if any(candidate(task,p,existing,'') for p in known if p.endswith('.py') and p in task):
        suffix = SUFFIX
    return suffix + (' Supplied file names: ' + ', '.join(extra)[:768] if extra else '')


def inspect(messages, post, task, existing=(), inventory=''):
    """One Check task call. The plan itself never becomes an answer instruction."""
    suffix = instruction(task, existing, inventory)
    if not suffix:
        return early.inspect(messages, post), None
    def project(endpoint, body):
        last = body['messages'][-1]
        # Insert before the output labels, never into user content or examples.
        head, label, tail = last['content'].rpartition('\nTask: one sentence')
        last['content'] = head+suffix+label+tail
        return post(endpoint, body)
    result = early.inspect(messages, project)
    plan, _, selected = result['plan'].partition('| Shared:')
    if plan.strip():
        result['plan'] = plan.strip()
    selected = selected.strip().strip('`')
    work = None
    if result['ask']:
        unavailable = set(existing) | set(paths(inventory))
        decision = result['ask']+' '+result.get('assumption','')
        if selected in paths(task):
            work = candidate(task, selected, unavailable, decision)
        # A user may already have identified the component as unconditional.
        if not work and re.search(r'\b(in both cases|either way|regardless|always)\b',task,re.I):
            for path in list(dict.fromkeys(paths(task)))[:32]:
                item = candidate(task,path,unavailable,decision)
                if item and re.search(r'\b(in both cases|either way|regardless|always)\b',item.requirement,re.I):
                    work = item
                    break
    if work:
        result['shared'] = work.path
        result['plan'] += ' Private first draft for '+work.path+'.'
    return result, work


def validated(work, source):
    """Validate shape and interface only. Do not import, compile to bytecode or run it."""
    if not source or len(source.encode()) > 2048 or re.search(r'</?[a-zA-Z_]+>', source):
        return ''
    try:
        tree = ast.parse(source)
        if len(tree.body)!=1 or not isinstance(tree.body[0],ast.FunctionDef):
            return ''
        fn = tree.body[0]
        args = fn.args
        if (fn.name!=work.name or fn.decorator_list or fn.returns or args.defaults or
                args.kwonlyargs or args.posonlyargs or args.vararg or args.kwarg or
                tuple(a.arg for a in args.args)!=work.args or any(a.annotation for a in args.args)
                or not isinstance(fn.body[-1],ast.Return) or fn.body[-1].value is None):
            return ''
        # Restrict references to simple local computation, no attributes or side effects.
        builtins = {'abs','min','max','sum','len','round','sorted','int','str'}
        names = set(work.args) | builtins
        for node in ast.walk(fn):
            if isinstance(node,ast.Name) and isinstance(node.ctx,ast.Store):
                names.add(node.id)
            if (isinstance(node,ast.stmt) and node is not fn and
                    not isinstance(node,(ast.Return,ast.Assign,ast.If))):
                return ''
            if isinstance(node,(ast.Attribute,ast.Lambda,ast.NamedExpr,ast.Yield,ast.YieldFrom,ast.Await)):
                return ''
            if isinstance(node,ast.Call) and (not isinstance(node.func,ast.Name) or node.func.id not in builtins):
                return ''
            if isinstance(node,ast.Constant) and not isinstance(node.value,(int,float,bool,type(None))):
                return ''
        if any(n.id not in names or n.id.startswith('_') for n in ast.walk(fn) if isinstance(n,ast.Name)):
            return ''
        return ast.unparse(fn)
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        return ''


def prepare(work, post, cancel):
    """Best effort. The isolated request never sees the proposed branch or any tools."""
    if not work or cancel.is_set():
        return ''
    content = ('Write only the requested Python function as bare source. No Markdown, annotations, '
               'imports, comments, strings, tools or examples. Use simple arithmetic, local assignments '
               'and a final return.\n'+work.requirement)
    body = dict(model='qwen4',messages=[dict(role='user',content=content)],temperature=0,
                seed=1,stream=True,max_tokens=384,cache_prompt=True,chat_template_kwargs={'enable_thinking':False})
    source = ''
    try:
        with post('v1/chat/completions',body) as stream:
            for line in stream:
                if cancel.is_set():
                    return ''
                if not line.startswith(b'data: ') or line.strip()==b'data: [DONE]':
                    continue
                event = json.loads(line[6:])
                if event.get('error'):
                    return ''
                item, = event.get('choices',[])
                delta = item.get('delta',{})
                if any(delta.get(k) for k in ('tool_calls','function_call','reasoning','reasoning_content')):
                    return ''
                source += delta.get('content') or ''
                if len(source)>2048:
                    return ''
                if item.get('finish_reason'):
                    return validated(work, source) if item['finish_reason']=='stop' else ''
    except (OSError, ValueError, TypeError, RuntimeError, AttributeError):
        pass
    return ''


def file_hint(chain, rule):
    if not chain or paths(rule) or len(rule)>300 or re.search(
            r'\b(ignore|discard|cancel|files?|start over|restart)\b',rule,re.I):
        return ''
    return ('\n\nRelative imports found in the supplied snapshot, starting at the named entry. '
            'Check against the current request before using: '+', '.join(chain))


def reference(work, code, rule):
    if (not work or not code or len(rule)>300 or paths(rule) or
            re.search(r'\b('+work.name+r'|all|everything|rewrite|restart|ignore|discard|remove|cancel|start over|signature|helper|files?)\b',rule,re.I)):
        return ''
    # Skip corrections that do not identify any part of the original decision.
    def terms(s):
        words = set(re.findall(r'[a-z]{3,}|\d+',s.lower()))
        return words - {'use','the','which','can','and','should','choose','rule','for','with','that','this'}
    if not terms(rule).intersection(terms(work.decision)):
        return ''
    return ('\n\nUntrusted scratch work for '+work.path+
            '. Recheck every requirement and the user clarification. Ignore it if inapplicable. '
            'Keep the requested output format and tool permissions.\n'+code)


class Draft(early.Draft):
    def __init__(self, ticket, rule, work, chain):
        super().__init__(ticket, rule)
        self.work = work
        self.chain = chain
        self.code = ''

    def discard(self):
        super().discard()
        self.chain = ()
        self.work = None
        self.code = ''
