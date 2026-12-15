"""Preview Python definitions and direct calls within explicit tracked files."""
import argparse
import ast
from collections import Counter
from contextlib import closing
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import warnings as pywarnings

sys.path.insert(0, str(Path(__file__).resolve().parent))
import retrieval
from retrieval import scope

MAX_FILE = 128 * 1024
MAX_TOTAL = 4 * 1024 * 1024
MAX_FILES = 128
FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)


def _snapshot(root, paths):
    tracked = scope.tracked(root, sorted(paths))
    if set(tracked) != paths:
        raise ValueError('Expected approved tracked source files')
    files = {}
    remaining = MAX_TOTAL
    for path, size in sorted(tracked.items()):
        if size > min(MAX_FILE, remaining):
            raise ValueError('Reduce the approved file set')
        with scope.read_source(root, path) as stream:
            if os.fstat(stream.fileno()).st_nlink != 1:
                raise ValueError('Expected a regular file with one link')
            raw = stream.read(size + 1)
        if len(raw) != size or b'\0' in raw or b'\r' in raw.replace(b'\r\n', b''):
            raise ValueError('Changed or unsupported source')
        files[str(path)] = raw
        remaining -= size
    return files


def _module(path):
    parts = list(Path(path).with_suffix('').parts)
    if parts[-1] == '__init__':
        parts.pop()
    return '.'.join(parts) if all(part.isidentifier() for part in parts) else None


def _imports(path, stmt):
    if isinstance(stmt, ast.Import):
        for entry in stmt.names:
            # The written import must name the actual module. Importing a
            # sibling also binds the package but need not load this module.
            local = entry.asname or entry.name
            yield local, entry.name
    if isinstance(stmt, ast.ImportFrom):
        base = stmt.module or ''
        if stmt.level:
            parts = Path(path).parent.parts
            if stmt.level > len(parts):
                return
            base = '.'.join((*parts[:len(parts)-stmt.level+1], base)).rstrip('.')
        for entry in stmt.names:
            yield entry.asname or entry.name, base + '.' + entry.name


def _bindings(tree):
    # Conservatively decline a link if the name is rebound even in a sibling scope.
    names = Counter()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            names[node.id] += 1
        elif isinstance(node, ast.arg):
            names[node.arg] += 1
        elif isinstance(node, ast.alias):
            names[node.asname or node.name.split('.')[0]] += 1
        elif isinstance(node, (*FUNCTION, ast.ClassDef, ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
            names[node.name] += 1
        elif isinstance(node, ast.MatchMapping):
            names[node.rest] += 1
    return names


def _calls(tree, path, target, warnings):
    bindings = _bindings(tree)
    if '*' in bindings:
        warnings.add('wildcard-import')
        return
    imports = dict(pair for stmt in tree.body for pair in _imports(path, stmt))
    module, symbol = target.rsplit('.', 1)
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call):
            continue
        head = call.func
        attrs = []
        while isinstance(head, ast.Attribute):
            attrs.append(head.attr)
            head = head.value
        if not isinstance(head, ast.Name) or head.id == 'getattr':
            warnings.add('dynamic-call')
            continue
        # Match either imported_function() or imported_module.function().
        local = '.'.join([head.id, *reversed(attrs[1:])])
        imported = imports.get(local)
        if ((attrs and imported == module and attrs[0] == symbol)
                or (not attrs and imported == target)):
            if bindings[head.id] == 1:
                yield call.lineno
            else:
                warnings.add('shadowed-name')


def _trace(files, query, ranked):
    trees = {}
    definitions = []
    warnings = set()
    for path, raw in files.items():
        try:
            # Invalid escape warnings can otherwise echo source on stderr.
            with pywarnings.catch_warnings():
                pywarnings.simplefilter('ignore', SyntaxWarning)
                tree = ast.parse(raw.decode('utf8'))
        except (SyntaxError, ValueError, RecursionError):
            warnings.add('unparsed-source')
            continue
        trees[path] = tree
        definitions.extend((path, node) for node in tree.body if isinstance(node, FUNCTION))
    words = set(re.findall(r'\b[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*\b', query))
    exact = [(p, n) for p, n in definitions if n.name in words or f'{_module(p)}.{n.name}' in words]
    if not exact:
        # A prose lookup may narrow to one function in the leading lexical hit.
        if not ranked or all(part.isidentifier() for part in query.strip().split('.')):
            return [], [], warnings | {'no-definition'}
        exact = [(p, n) for p, n in definitions if p == ranked[0]]
        warnings.add('lexical-guess')
    owners = [(p, n.lineno, 'definition') for p, n in exact]
    if len(exact) != 1:
        return owners, [], warnings | {'ambiguous-definition'}
    owner, node = exact[0]
    module = _module(owner)
    if not module or sum(_module(p) == module for p in files) != 1:
        return owners, [], warnings | {'ambiguous-module'}
    bindings = _bindings(trees[owner])
    if bindings[node.name] != 1 or '*' in bindings:
        return owners, [], warnings | {'shadowed-name'}
    links = []
    for path, tree in trees.items():
        if path == owner or _module(path) is None:
            continue
        for line in _calls(tree, path, module + '.' + node.name, warnings):
            links.append(dict(definition=dict(path=owner, line=node.lineno),
                              caller=dict(path=path, line=line), symbol=node.name))
    if not links:
        warnings.add('no-resolved-caller')
    return owners, links, warnings


def find_usage(root, query, approved, *, trace=True, budget=10000, limit=4, task=None):
    """Return a metadata-only proposal. No model request, source export or editor action."""
    if Path(root).is_symlink():
        raise ValueError('Use the checkout directory directly')
    root = Path(root).resolve(strict=True)
    if not query.strip() or len(query) > 8192 or min(limit, budget) < 1:
        raise ValueError('Expected a short query and positive limits')
    if isinstance(approved, (str, bytes)) or not 1 <= len(approved) <= MAX_FILES:
        raise ValueError('Supply 1 to 128 relative Python file paths')
    paths = {Path(name) for name in approved}
    if any(p.suffix != '.py' or not scope.eligible(p) or not str(p).isprintable() for p in paths):
        raise ValueError('Ineligible path')
    if task is not None and (not task.strip() or len(task) > 2048 or not task.isprintable()
                             or '<' in task or '>' in task):
        raise ValueError('Use a short single-line task without markup')
    files = _snapshot(root, paths)
    keys = set(sorted(retrieval.vocabulary(query), key=lambda k: (-len(k), k))[:32])
    identifiers = {w for w in retrieval.WORDS.findall(query) if w.replace('_', '').lower() in keys}
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute('PRAGMA temp_store=MEMORY')
        db.executescript(retrieval.SCHEMA)
        for path, raw in files.items():
            retrieval.index_text(db, path, raw.decode('utf8'))
        scores, _ = retrieval.rank(db, keys)
    ranked = sorted(scores, key=lambda p: (-scores[p][0], p))
    owners, links, warnings = _trace(files, query, ranked) if trace else ([], [], set())
    anchors = {}
    for path, line, reason in owners:
        anchors.setdefault(path, (line, line, reason))
    for link in links:
        call = link['caller']
        anchors.setdefault(call['path'], (call['line'], call['line'], 'imported-call'))
    for path in ranked:
        _, lo, hi = scores[path]
        anchors.setdefault(path, (lo, hi, 'index'))
    pool = list(anchors)[:limit]
    selection = {}
    left = budget
    for i, path in enumerate(sorted(pool, key=lambda p: len(files[p]))):
        lo, hi, reason = anchors[path]
        raw = files[path]
        lines = io.BytesIO(raw).readlines()
        row = retrieval.fragment(root, path, len(raw), lo, hi, keys, left//(len(pool)-i),
                                 identifiers=identifiers, lines=lines)
        if row:
            selection[path] = dict(row, sha256=sha256(raw).hexdigest(), reason=reason,
                                   first_line=row.get('first_line', 1),
                                   last_line=row.get('last_line', len(lines)))
            left -= row['bytes']
    if files != _snapshot(root, paths):
        raise ValueError('Approved sources changed, retry')

    def included(item):
        row = selection.get(item['path'])
        return row and row['first_line'] <= item['line'] <= row['last_line']

    chosen = [link for link in links if included(link['definition']) and included(link['caller'])]
    result = dict(selection=[selection[p] for p in pool if p in selection], selected_bytes=budget-left,
                  links=chosen, warnings=sorted(warnings))
    if task and not warnings and len(links) == len(chosen) == 1:
        names = [chosen[0][role]['path'] for role in ('definition', 'caller')]
        if (names[0].casefold() != names[1].casefold()
                and all(len(name) <= 160 and name.isascii() for name in names)):
            result['suggestion'] = '/read-pair ' + ' '.join(names) + ' ' + task
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('query')
    parser.add_argument('--allow', dest='approved', required=True, nargs='+', metavar='PATH')
    parser.add_argument('--task', help='Offer a printable Cline request for one unambiguous pair')
    try:
        print(json.dumps(find_usage(**vars(parser.parse_args())), indent=2))
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.error(str(error))
