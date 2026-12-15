"""Synthetic project histories with closed neighbouring work and live corrections."""
from random import Random

SITES = 'Holly Flint Tide Peel Ash Indigo Brick Alder Laurel Jetty Granite Drift Loom Wharf'.split()
PARTS = 'billing lookup roster display intake audit delivery checkout export renewal receipt'.split()


def archive(seed, n):
    rng = Random(seed)
    records = []
    for i in range(n):
        site, area = rng.choice(SITES), rng.choice(PARTS)
        code = f'{site[:2].upper()}-{seed*1000+i}'
        prefix = f'{code} | {site} | {area} | '
        old, new = rng.sample(range(2,90),2)
        summary = rng.choice([
            f'The first draft used {old} as the minimum age. The final signoff used {new}. Existing members kept their original dates.',
            f'We moved {old} incomplete orders out of the queue and kept the first entry for each account. There were {new} matching rows in the export.',
            f'The release switched the flag from active to pending for {old} accounts. The notes field went back to a {new} character limit.',
            f'Old timeouts of {old} seconds led to repeat submissions. The new build waits {new} seconds and shows a receipt before retrying.',
            f'The clerk approved the latest amendment to each record. The import ignored {old} duplicates but still counted the {new} reversals.',
            f'We settled on a fixed handling charge of {old} cents, with no extra charge for the first {new} units. Those fees are already included in the total.',
            f'The query used to skip the first {old} rows. This branch uses the last {new} instead and keeps rows whose recorded value is zero.',
            f'A test used sample tag K{old} and expected {new}. It belonged to the old code path and was retired with the nightly upload.',
            f'The written guide reversed the two fields on page {old}. We corrected the wording and checked {new} sign-in sheets by hand.',
            f'The page now shows up to {old} accounts, sorted by most recent date. We kept {new} rows for the audit preview and suppressed duplicate labels.',
        ])
        records.append(prefix + summary)
    return records


def histories(group):
    n = {'medium': 78, 'long': 390}[group]
    cases = []
    for i, (key, category, binding, update, last, fixed, expected) in enumerate(TASKS):
        # Same irrelevant records in the smaller view, with extra records interleaved.
        blocks = archive(i+1,390)[::390//n]
        turns = [binding]
        for block in range(6):
            rows = blocks[block*n//6:(block+1)*n//6]
            turns.append('Closed items from a separate site, for the archive.\n'+'\n'.join(rows))
            if block == 2:
                turns.append(update)
        turns.append(last)
        cases.append(dict(id=key, category=category, turns=tuple(turns), fixed=fixed, expected=expected))
    return tuple(cases)


TASKS = (
    ('manifest','extraction',
     'We are preparing the live manifest for the Maple site. Only records marked cleared count. '
     'Use the dispatch code with its leading zeros. I originally wanted the earliest dispatch per route. '
     'The following archive excerpts document other sites with their own rules. They do not govern Maple.',
     'One correction to our live manifest. Use the last qualifying dispatch for each route, even when a later '
     'uncleared record exists. The list will be for routes G and L, in that order. Our printer uses a single '
     'vertical bar between codes without spaces.',
     'Time to print Maple. Give me only the one line for the two routes we settled on, in the requested format. '
     'Rows in the attached live table run from earliest to latest.',
     'route status dispatch\nG cleared 0084\nL cleared 0091\nG cleared 0007\nL pending 0096\n'
     'L cleared 0014\nG pending 0023\nK cleared 0029',
     '0007|0014'),
    ('repair','code',
     'The Brook importer needs a Python fix. Only change the return line. Our tuple layout is fixed and the '
     'consumer requires the field values in the order requested, even if they are zero. For now I think the '
     'consumer wants net, then fee, then tax. The archive entries that follow belong to other sites.',
     'I checked the actual Brook consumer. It requires tax first, then net, then fee. '
     'Correction to the input schema too. Each incoming row is (reference, fee, net, tax). '
     'A previous version put tax before net. Always use zero-based positions.',
     'Make that Brook repair now. Reply with only the replacement Python return statement. '
     'Use exactly the form return (row[i], row[j], row[k]) with i, j and k replaced by the three '
     'integer indices. Include the spaces shown. No indentation or fences.',
     'def export_totals(row):\n    return (row[2], row[1], row[3])',
     'return (row[3], row[2], row[1])'),
)
