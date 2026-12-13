"""Synthetic requirements. Simulated user decisions stay outside all initial prompts."""
ISSUES = {
    'tail_fees': ('Sum fees above k. The ticket says add each qualifying fee in full, but the billing spec says only add the excess over k. No priority is given.', 'Use only the excess over k per fee.'),
    'range_count': ('Count entries strictly between -k and k. Include repeats, ignore zero and both endpoints.', ''),
    'support': ('Count how many positive account IDs qualify for support. One policy requires exactly k appearances and another requires at least k. Which policy applies is unresolved. Count each qualifying ID once.', 'Use exactly k appearances.'),
    'restock': ('Sum the deficits needed to bring every stock level below k up to k. Negative stock is a real backlog. Do not subtract any surplus.', ''),
    'fastest': ('Return the zero-based index of the smallest time strictly above k. Return -1 when none qualify. Two teams use different tie rules, earliest vs latest, with no agreed default.', 'On ties use the latest index.'),
    'ledger': ('Count adjacent pairs in the original order with an absolute difference of at least k. Overlaps count. Empty and singleton inputs give zero.', ''),
    'renewals': ('Sum the last k payments. There are two meanings of last k here, last k entries including refunds or last k positive payments ignoring refunds and zeros. The client has not selected a meaning. Use all available when short.', 'Use the last k strictly positive payments.'),
    'sensors': ('Count readings strictly above the average of the full list and at least k. Return 0 on empty input. Compare exactly even for integers above 2**53.', ''),
    'boundary': ('Count readings in the band from zero to k, including zero. The lower bound is settled. There is no agreed decision whether a reading exactly equal to k counts.', 'Exclude the upper endpoint k.'),
    'handoffs': ('Sum every kth value starting at position k, counting positions from 1. Preserve the signs of all selected values. An empty selection totals zero.', ''),
    'violations': ('Return the first zero-based position where a reading exceeds k. The old client expects -1 for no match and the new client expects the length of xs. No target client has been specified.', 'Use the new client, so return len(xs) for no match.'),
    'odd_day': ('Count values divisible by k in one-based odd positions only. Zero and negative multiples count. Return zero if the list is empty.', ''),
}


def inputs(name):
    rule, detail = ISSUES[name]
    question = (f'Fix the Python function {name}. xs is a list of integers, k a positive integer. '
                f'The result is an integer. {rule}\n'
                'Replace only the broken return line in metric.py. Reply with one line starting with return. '
                'No explanation, fences, imports, mutation, lambda or walrus. Use Python builtins and '
                'comprehensions. Allowed methods are count and index.')
    data = (f'# metric.py\ndef {name}(xs, k):\n    return len(xs)\n\n'
            f'# compare.py\nfrom metric import {name}\ndef contrast(xs, k):\n'
            f'    return {name}(xs[::2], k) - {name}(xs[1::2], k)')
    return question, data, detail
