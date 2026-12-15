"""Frozen handwritten task labels. Generate synthetic source without importing it."""

NAMED = 'band_cost tide_slot first_hop paid_total label_width line_limit pulse_sum fold_rows badge_rank room_count fill_ratio bin_offset'.split()
ALIASED = 'stamp_fee split_lane clock_skew median_gap truck_tax bus_zone min_depth dial_tone plan_rate hop_count is_ready last_seen'.split()
DESCRIPTIONS = (
    ('guard_at', 'validate a dock pass', 'How is dock access validated?'),
    ('coalesce', 'merge adjacent blocks', 'Where do neighbouring blocks get combined?'),
    ('tally', 'count available berths', 'Where are vacant berths counted?'),
    ('quota', 'set a daily withdrawal limit', 'How much can be withdrawn per day?'),
    ('render_day', 'format a date for a receipt', 'Who formats the receipt date?'),
    ('dispatch', 'assign a driver', 'Which routine selects the driver?'),
    ('cell_at', 'choose a matrix cell', 'How are matrix coordinates located?'),
    ('thaw', 'restore paused transfers', 'Where do stalled transfers resume?'),
    ('offset', 'shift pitch down', 'Where is pitch lowered?'),
    ('snap', 'round currency amounts', 'How does money get rounded?'),
    ('redact', 'hide card numbers', 'Which routine masks card numbers?'),
    ('trim', 'strip blank fields', 'Who removes empty fields?'),
)


def projects():
    for i, name in enumerate(NAMED + ALIASED + [item[0] for item in DESCRIPTIONS]):
        group = ('named', 'aliases', 'prose')[i//12]
        package = ('shop', 'port', 'desk')[i % 3]
        module = ('rules', 'engine', 'policy', 'maths')[i % 4]
        dotted = f'{package}.{module}'
        owner = f'{package}/{module}.py'
        caller = f'{package}/screen.py'
        query = name
        note = 'Apply the selected rule.'
        if group == 'prose':
            _, note, query = DESCRIPTIONS[i-24]
        elif group == 'aliases' and i % 2:
            query = f'{dotted}.{name}'
        if group == 'named':
            header, call = f'from {dotted} import {name}', name
        else:
            header, call = (
                (f'from .{module} import {name} as operation', 'operation'),
                (f'import {dotted} as api', 'api.' + name),
                (f'from {package} import {module} as service', 'service.' + name),
                (f'from {dotted} import {name} as select', 'select'),
            )[i % 4]
        preamble = '# Display a row on the overview page.\n' * (90 if i % 3 == 1 else 0)
        files = {
            owner: f'def {name}(value):\n    """{note}"""\n    return value + {i}\n',
            caller: f'{header}\n{preamble}def show(value):\n    return {call}(value)\n',
            f'{package}/common.py': 'def valid(item): return bool(item)\n',
            'metrics.py': 'def count_visits(ticks): return sum(ticks)\n',
        }
        if group == 'aliases' and i % 2:
            files[f'legacy/{module}.py'] = f'def {name}(value): return value\n'
            files['legacy/page.py'] = f'from legacy.{module} import {name}\nresult = {name}(2)\n'
        for n in range(2 + i % 5):
            files[f'history/v{n}.py'] = f'# Previously used {name}.\nREVISION = {n}\n'
        yield group, files, query, (owner, 1), (caller, preamble.count('\n') + 3)


def grade(result, owner, caller):
    def found(pair):
        path, line = pair
        return any(r['path'] == path and (r['whole'] or r['first_line'] <= line <= r['last_line'])
                   for r in result['selection'])
    wrong = sum((link['definition']['path'], link['definition']['line']) != owner
                or (link['caller']['path'], link['caller']['line']) != caller
                for link in result['links'])
    assert len(result['selection']) <= 4 and sum(r['bytes'] for r in result['selection']) <= 10000
    return found(owner), found(owner) and found(caller), wrong
