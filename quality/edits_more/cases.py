"""Synthetic development replacements. Each witness gives input, original and target."""
from collections import namedtuple

Edit = namedtuple('Edit', 'request source replacements witnesses')
HELDOUT = {}  # This package contains only development examples.
DEV = {
    'py_expiry': Edit(
        'A lease ends after ttl ticks or at the absolute cap, whichever comes first. '
        'It is valid from start inclusive until expiry exclusive. Use min and a chained '
        'comparison. Assume integer ticks, ttl >= 0 and cap >= start.',
        '''# lease.py
def expires(start, ttl, cap):
A|    return max(start + ttl, cap)

# worker.py
from lease import expires
def valid(start, ttl, cap, now):
B|    return now <= expires(start, ttl, cap)''',
        (('return min(start + ttl, cap)', 'return min(cap, start + ttl)'),
         ('return start <= now < expires(start, ttl, cap)',)),
        (((4, 2, 10, 6), True, False), ((4, 9, 8, 9), True, False),
         ((4, 3, 10, 3), True, False), ((4, 2, 10, 4), True, True))),
    'cpp_week': Edit(
        'Internally Monday is zero, Sunday six. The public API uses one to seven. '
        'shift takes and returns internal days. move takes and returns public days. '
        'Handle offsets from -100 to 100 using double modulo in shift. Call shift once.',
        '''// week.hpp
inline int shift(int day, int delta) {
A|    return (day + delta) % 7;
}
// calendar.cpp
#include "week.hpp"
int move(int day, int delta) {
B|    return shift(day, delta);
}''',
        (('return ((day + delta) % 7 + 7) % 7;', 'return (((day + delta) % 7) + 7) % 7;'),
         ('return shift(day - 1, delta) + 1;',)),
        (((1, -2), -1, 6), ((1, -1), 0, 7), ((7, 0), 0, 7), ((7, 1), 1, 1))),
    'js_labels': Edit(
        'A null or undefined label inherits the fallback. Keep empty strings. Return '
        'an uppercase string without trimming. Use ?? in choose and call choose before '
        'converting case. Both fallback and any provided label are strings.',
        '''// choose.js
export function choose(label, fallback) {
A|    return label || fallback;
}
// display.js
import { choose } from './choose.js';
export function display(label, fallback) {
B|    return choose(label, fallback.toUpperCase());
}''',
        (('return label ?? fallback;',), ('return choose(label, fallback).toUpperCase();',)),
        ((('', 'draft'), 'DRAFT', ''), ((' a ', 'b'), ' a ', ' A '),
         ((None, 'draft'), 'DRAFT', 'DRAFT'))),
    'py_offer': Edit(
        'Offers are integer tuples (price, delivery, rating, id). Exclude negative '
        'deliveries but allow zero. Minimize delivered cost, then prefer higher rating, '
        'then smaller id. Use a list comprehension and a tuple key with variable o.',
        '''def best(offers):
A|    eligible = [o for o in offers if o[1] > 0]
    if not eligible:
        return None
B|    return min(eligible, key=lambda o: o[0])[3]''',
        (('eligible = [o for o in offers if o[1] >= 0]',),
         ('return min(eligible, key=lambda o: (o[0] + o[1], -o[2], o[3]))[3]',)),
        (([(3, 0, 1, 5)], None, 5), ([(1, 5, 1, 4), (3, 1, 1, 2)], 4, 2),
         ([(1, 3, 1, 4), (2, 2, 2, 5)], 4, 5), ([(2, 1, 8, 9), (2, 1, 8, 3)], 9, 3),
         ([(1, -2, 5, 4)], None, None))),
    'cpp_quota': Edit(
        'Process small positive requests in order. Reject an oversized request '
        'without spending anything and continue with later ones. Exact fits succeed. '
        'Return the accepted count. Keep the early guard and compound assignment.',
        '''#include <vector>
int accepted(int left, const std::vector<int>& requests) {
    int count = 0;
    for (int n : requests) {
A|        if (n >= left) break;
B|        left -= 1;
        ++count;
    }
    return count;
}''',
        (('if (n > left) continue;', 'if (left < n) continue;'), ('left -= n;',)),
        (((4, [4]), 0, 1), ((5, [7, 2, 3]), 0, 2), ((5, [3, 3, 1]), 3, 2),
         ((0, [1]), 0, 0))),
    'js_maxima': Edit(
        'Return every index tied for the highest value in input order. Reset the '
        'result on a strict improvement. Keep negative values and return [] for '
        'empty input. Use -Infinity and a one-line else if with strict equality.',
        '''function peaks(xs) {
A|    let best = 0;
    let out = [];
    xs.forEach((x, i) => {
        if (x > best) {
            best = x;
B|            out.push(i);
C|        }
    });
    return out;
}''',
        (('let best = -Infinity;',), ('out = [i];',),
         ('} else if (x === best) out.push(i);', '} else if (x === best) { out.push(i); }')),
        (([-2, -1, -1], [], [1, 2]), ([1, 4, 3, 4], [0, 1], [1, 3]),
         ([0, 0], [], [0, 1]), ([], [], []))),
}
