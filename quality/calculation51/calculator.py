"""One bounded, data-only tool call for an opt-in headless trial. Standard library only."""
from fractions import Fraction
from heapq import heappop, heappush
from itertools import combinations
import json
import re


def require(condition):
    if not condition:
        raise ValueError('Unsupported calculation')


def integer(value, minimum, maximum):
    require(type(value) is int and minimum <= value <= maximum)
    return value


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def reject(_):
    raise ValueError('Expected integers')


# Bind references from the original text. No model-supplied strings may replace data.
NUMBER = r'-?[0-9]{1,8}'
SEP = r'(?:[ \t]*,[ \t]*|[ \t]+)'
ROW = re.compile(rf'(?:([A-Za-z])(?:[ \t]+|:[ \t]*))?({NUMBER}(?:{SEP}{NUMBER})+)')
VECTOR = re.compile(rf'(?<![.\w+-]){NUMBER}(?:{SEP}{NUMBER}){{2,}}(?!\w|\.[0-9])')
JOB_HEADER = re.compile(r'\bJobs\s+are\s+\(name,\s+arrival\s+minute,\s+duration\):')
JOB = re.compile(r'\( *([A-Z]{1,8}) *, *([0-9]{1,8}) *, *([0-9]{1,8}) *\)')
SCHEDULE = re.compile(
    r'(?:/algorithm )?One machine runs one job at a time, without preemption\. '
    r'When free, take the shortest available job, breaking ties by alphabetically earliest name\. '
    + JOB_HEADER.pattern + r' *([^.]+)\. Give completion minutes in '
    r'(alphabetical job|[A-Z, ]+) order\.'
    r'(?: Return only a JSON array of integers\.| Return just a JSON array, no Markdown or explanation\.)?')


def job_rows(question):
    """Bind a single complete scheduling request. Never discard unparsed rules or rows."""
    match = SCHEDULE.fullmatch(' '.join(question.split()))
    if not match:
        return []
    rows = []
    names = set()
    for item in re.split(r'(?<=\)) *, *', match[1]):
        row = JOB.fullmatch(item)
        if not row or len(rows) == 64 or row[1] in names or not int(row[3]):
            return []
        names.add(row[1])
        rows.append((row[1], int(row[2]), int(row[3])))
    if match[2] != 'alphabetical job' and re.split(r' *, *', match[2]) != sorted(names):
        return []
    return rows


def schedule(rows):
    """Run each job to completion, admitting all arrivals before the next choice."""
    pending = sorted(rows, key=lambda row: row[1], reverse=True)
    ready, finished = [], {}
    minute = 0
    while pending or ready:
        if not ready:
            minute = max(minute, pending[-1][1])
        while pending and pending[-1][1] <= minute:
            name, _, duration = pending.pop()
            heappush(ready, (duration, name))
        duration, name = heappop(ready)
        minute += duration
        finished[name] = minute
    return [finished[name] for name in sorted(finished)]


# Operation -> (specialist domain, required source kind). The default still
# offers every applicable operation. A selector narrows both prompt and reply.
OPERATIONS = {
    'stride': ('exact-text', 'T'),
    'runs': ('exact-text', 'T'),
    'subsets': ('optimization', 'V'),
    'tour': ('optimization', 'M'),
    'observe': ('math', None),
    'calc': ('math', None),
    'schedule': ('optimization', 'J'),
}


def _request(question):
    require(type(question) is str and 0 < len(question) <= 16384)
    selected = kind = None
    if question.lstrip().startswith('@'):
        fields = question.split(maxsplit=1)
        require(len(fields) == 2 and not fields[1].startswith(('@', '/')))
        selected, question = fields[0][1:], fields[1]
        require(selected in OPERATIONS)
        kind = OPERATIONS[selected][1]
        require(bool(JOB_HEADER.search(question)) == (kind == 'J'))
    data = _references(question, kind) if not selected or kind else {}
    if kind:
        require(kind+'1' in data)
    return question, selected, data


def selected_domain(question):
    """Return the explicitly selected domain only for an available operation."""
    _, selected, _ = _request(question)
    return OPERATIONS[selected][0] if selected else None


def sources(question):
    return _request(question)[2]


def _references(question, kind):
    if JOB_HEADER.search(question):
        rows = job_rows(question)
        return {'J1': rows} if rows else {}
    texts = []
    if kind in (None, 'T'):
        for match in re.finditer(r'[a-zA-Z0-9]{12,}|"([a-zA-Z0-9]{1,11})"', question):
            texts.append(match.group(1) or match.group())
        texts = sorted(dict.fromkeys(texts), key=len, reverse=True)
    vectors, matrices = _numeric_sources(question) if kind != 'T' else ([], [])
    return {prefix+str(i): value
            for prefix, entries in [('T', texts), ('V', vectors), ('M', matrices)]
            if kind is None or prefix == kind
            for i, value in enumerate(entries[:8], 1)}


def _numeric_sources(question):
    vectors, matrices, block = [], [], []
    for line in question.splitlines() + ['']:
        row = ROW.fullmatch(line.strip())
        if row:
            block.append((row[1], [int(s) for s in re.findall(NUMBER, row[2])]))
            continue
        if block:
            labels, rows = zip(*block)
            n = len(block)
            if n == 1:
                vectors.append(rows[0])
            elif (n <= 13 and all(len(r) == n for r in rows)
                  and (not any(labels) or (all(labels) and len(set(labels)) == n))):
                matrices.append(rows)
            block.clear()
        for match in VECTOR.finditer(line):
            vectors.append([int(s) for s in re.findall(NUMBER, match.group())])
    vectors = [v for v in vectors if 2 <= len(v) <= 24 and sum(map(abs, v)) <= 4096]
    return vectors, matrices


def prompt(question):
    """Keep the request intact. Generate the list of available input references."""
    question, selected, data = _request(question)
    parts = [question, 'For the calculator step, defer the final answer. Select exactly one '
             'JSON call. Use the actual parameters from the request, never example numbers. '
             'The tool returns the exact answer. No code, Markdown or commentary.']
    if JOB_HEADER.search(question):
        if 'J1' in data:
            parts.append(f'J1 = {len(data["J1"])} jobs in input order. '
                         '{"op":"schedule","jobs":"J1","policy":"shortest","tie_break":"name"} '
                         'returns completion minutes in alphabetical order for one non-preemptive '
                         'machine choosing the shortest available job, then earliest name.')
        parts.append('If no operation exactly fits use {"op":"skip"}. Return the JSON object only.')
        return '\n'.join(parts)
    for key, value in data.items():
        if key.startswith('T'):
            preview = value if len(value) <= 20 else value[:10]+'...'+value[-8:]
            parts.append(f'{key} = text {preview} ({len(value)} characters)')
        elif key.startswith('V'):
            parts.append(f'{key} = integer list {value}')
        else:
            parts.append(f'{key} = {len(value)} by {len(value)} matrix, rows in input order')
    if 'T1' in data and selected in (None, 'stride'):
        parts.append('{"op":"stride","text":"T1","first":2,"step":3} read every third character '
                     'starting at position 2 (one-based), concatenate until end.')
    if 'T1' in data and selected in (None, 'runs'):
        parts.append('{"op":"runs","text":"T1","char":"x"} comma-separated lengths of each '
                     'maximal run of the target character in order.')
    if 'V1' in data:
        parts.append('{"op":"subsets","values":"V1","size":3,"sum":12,"spacing":"cycle"} '
                     'count unordered sets of distinct indices with exact size and sum. '
                     'spacing is "cycle" for nonadjacent including wraparound, "line" for '
                     'nonadjacent without wraparound, "any" if no spacing rule.')
    if 'M1' in data:
        parts.append('{"op":"tour","matrix":"M1"} minimum round-trip cost visiting every '
                     'vertex once and returning to the start. Directed costs, row to column.')
    if selected in (None, 'observe'):
        parts.append('{"op":"observe","items":"WXYZ","hidden":1,"orders":["WXY","YXW"],'
                     '"seen":"WX","query":"Z"} conditional probability that query belongs to a '
                     'uniform hidden subset. Specify the FULL population, number hidden, all equally '
                     'likely independent scan orders and the observed sequence. Each scan skips hidden '
                     'items, displaying the first nonhidden items in order. Output reduced fraction.')
    if selected in (None, 'calc'):
        parts.append('{"op":"calc","expr":"(12+6)/4"} exact arithmetic using digits, decimals, '
                     'parentheses and + - * /. Reduced fraction or integer. Add "decimal":true '
                     'for exact terminating decimals.')
    parts.append('If no operation exactly fits use {"op":"skip"}. Return the JSON object only.')
    return '\n'.join(parts)


def count_sets(values, size, target, spacing):
    """Count subsets by prefix length, selection count, subtotal and last bit."""
    integer(size, 0, len(values))
    integer(target, -100000000, 100000000)
    require(spacing in ('cycle', 'line', 'any'))
    total = 0
    for first in range(min(size, 1)+1):
        states = {(first, first*values[0], first): 1}
        for value in values[1:]:
            following = {}
            for (used, subtotal, last), ways in states.items():
                skip = used, subtotal, 0
                following[skip] = following.get(skip, 0) + ways
                if used < size and (not last or spacing == 'any'):
                    take = used+1, subtotal+value, 1
                    following[take] = following.get(take, 0) + ways
            require(len(following) <= 65536)
            states = following
        for last in (0, 1):
            if not (first and last and spacing == 'cycle'):
                total += states.get((size, target, last), 0)
    return total


def minimum_cycle(matrix):
    """Held-Karp subset DP, anchored at vertex zero by rotation invariance."""
    n = len(matrix)
    costs = {(1, 0): 0}
    for _ in range(n-1):
        following = {}
        for (mask, end), cost in costs.items():
            for dest in range(1, n):
                bit = 1 << dest
                if not mask & bit:
                    key = mask | bit, dest
                    candidate = cost + matrix[end][dest]
                    if key not in following or candidate < following[key]:
                        following[key] = candidate
        costs = following
    return min(cost + matrix[end][0] for (_, end), cost in costs.items())


def probability(items, hidden, orders, seen, query):
    """Condition a uniformly sampled hidden subset on a partial filtered scan."""
    require(type(items) is str and re.fullmatch('[a-zA-Z0-9]{2,16}', items))
    require(len(set(items)) == len(items))
    integer(hidden, 1, len(items)-1)
    require(type(orders) is list and 1 <= len(orders) <= 8)
    require(type(query) is str and len(query) == 1 and query in items)
    for labels in orders + [seen]:
        require(type(labels) is str and 0 < len(labels) <= len(items))
        require(len(set(labels)) == len(labels) and set(labels) <= set(items))
    yes = count = 0
    for selection in combinations(items, hidden):
        chosen = set(selection)
        for order in orders:
            visible = ''.join(x for x in order if x not in chosen)
            if visible.startswith(seen):
                count += 1
                yes += query in chosen
    require(count)
    answer = Fraction(yes, count)
    return f'{answer.numerator}/{answer.denominator}'


TOKEN = re.compile(r'[0-9]{1,16}(?:\.[0-9]{1,12})?|[-+*/()]')


def arithmetic(expr, decimal=False):
    """A small rational expression grammar. No language/runtime evaluation."""
    require(type(expr) is str and len(expr) <= 256 and type(decimal) is bool)
    tokens = []
    i = 0
    while i < len(expr):
        if expr[i].isspace():
            i += 1
            continue
        match = TOKEN.match(expr, i)
        require(match and len(tokens) < 96)
        tokens.append(match.group())
        i = match.end()
    tokens.append(None)
    cursor = 0

    def expression(priority=0):
        nonlocal cursor
        token = tokens[cursor]
        cursor += 1
        if token == '(':
            result = expression()
            require(tokens[cursor] == ')')
            cursor += 1
        elif token in ('+', '-'):
            result = expression(3) * (-1 if token == '-' else 1)
        else:
            require(token and token[0].isdigit())
            result = Fraction(token)
        levels = {'+': 1, '-': 1, '*': 2, '/': 2}
        while levels.get(tokens[cursor], 0) > priority:
            op = tokens[cursor]
            cursor += 1
            right = expression(levels[op])
            if op == '+':
                result += right
            elif op == '-':
                result -= right
            elif op == '*':
                result *= right
            else:
                result /= right
            require(max(result.numerator.bit_length(), result.denominator.bit_length()) <= 256)
        return result

    answer = expression()
    require(tokens[cursor] is None)
    if not decimal or answer.denominator == 1:
        return str(answer)
    scaled = abs(answer.numerator)
    for places in range(1, 25):
        scaled *= 10
        whole, remainder = divmod(scaled, answer.denominator)
        if not remainder:
            digits = str(whole).zfill(places+1)
            return ('-' if answer < 0 else '') + digits[:-places] + '.' + digits[-places:]
    raise ValueError('No short exact decimal')


def run(question, reply, *, accept_lists=True):
    """Original strict grading path, including reference-only text arguments."""
    result = resolve(question, reply, accept_lists=accept_lists, bind_text=False)
    return result[1] if result else None


def resolve(question, reply, *, accept_lists=True, bind_text=True):
    """Validate once and expose the operation actually used by the solver."""
    try:
        require(type(reply) is str and len(reply) <= 2048)
        call = json.loads(reply, object_pairs_hook=unique, parse_constant=reject, parse_float=reject)
        require(type(call) is dict)
        op = call.pop('op')
        question, selected, data = _request(question)
        require(selected is None or selected == op)

        # An explicit text operation may copy a source verbatim. Bind only a
        # complete, unique match. Never reinterpret an ID as literal data.
        if bind_text and selected in ('stride', 'runs'):
            ref = call['text']
            require(type(ref) is str)
            if not re.fullmatch(r'[A-Za-z][0-9]+', ref):
                matches = [key for key, text in data.items() if text == ref]
                require(len(matches) == 1)
                call['text'] = matches[0]
        operation = {'op': op, **call}

        def lookup(key, prefix):
            ref = call[key]
            if accept_lists and prefix == 'V' and type(ref) is list:
                require(all(type(n) is int for n in ref))
                for name, values in data.items():
                    if name.startswith(prefix) and ref == values:
                        return values
                raise ValueError('Copied vector differs from the question')
            require(type(ref) is str and ref.startswith(prefix))
            return data[ref]

        if JOB_HEADER.search(question):
            require(op == 'schedule' and call.keys() == {'jobs', 'policy', 'tie_break'})
            require(call['policy'] == 'shortest' and call['tie_break'] == 'name')
            answer = json.dumps(schedule(lookup('jobs', 'J')), separators=(',', ':'))
        elif op == 'stride' and call.keys() == {'text', 'first', 'step'}:
            text = lookup('text', 'T')
            first = integer(call['first'], 1, len(text))
            step = integer(call['step'], 1, 16384)
            answer = text[first-1::step]
        elif op == 'runs' and call.keys() == {'text', 'char'}:
            text, char = lookup('text', 'T'), call['char']
            require(type(char) is str and len(char) == 1 and char in text)
            answer = ','.join(str(len(group)) for group in re.findall(re.escape(char)+'+', text))
        elif op == 'tour' and call.keys() == {'matrix'}:
            answer = str(minimum_cycle(lookup('matrix', 'M')))
        elif op == 'subsets' and call.keys() == {'values', 'size', 'sum', 'spacing'}:
            answer = str(count_sets(lookup('values', 'V'), call['size'], call['sum'], call['spacing']))
        elif op == 'observe' and call.keys() == {'items', 'hidden', 'orders', 'seen', 'query'}:
            if accept_lists and type(call['items']) is list:
                require(all(type(x) is str and len(x) == 1 for x in call['items']))
                call['items'] = ''.join(call['items'])
            answer = probability(**call)
        elif op == 'calc' and call.keys() in ({'expr'}, {'expr', 'decimal'}):
            answer = arithmetic(**call)
        else:
            return None
        return (operation, answer) if 0 < len(answer) <= 2048 else None
    except (ValueError, KeyError, RecursionError, ZeroDivisionError):
        return None
