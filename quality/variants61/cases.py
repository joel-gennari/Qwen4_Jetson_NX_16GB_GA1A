"""A fixed Python patch-selection screen. Only the prompt travels to the model."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    id: str
    answer: str
    issue: str
    source: str
    choices: tuple

    @property
    def prompt(self):
        menu = '\n'.join(f'{key}. {code}' for key, code in zip('ABCD', self.choices))
        return (f'Repair this Python project. {self.issue}\n\n{self.source}\n\n'
                f'Choose the expression that replaces TODO in the helper.\n{menu}\n'
                'Return only the single uppercase letter A, B, C or D.')


def grade(case, text):
    """Classify visible text only. The caller must also check termination."""
    letter = text.strip() if isinstance(text, str) else ''
    if len(letter) != 1 or letter not in 'ABCD':
        return 'format'
    return 'pass' if letter == case.answer else 'wrong'


CASES = (
    Case('caption', 'C',
         'Transcript markers are inclusive sample indices. The final bucket sometimes vanishes. '
         'Return every bucket touched by the nonempty interval, even at a boundary. '
         'Samples start at zero and width is positive.',
         """# captions.py
from buckets import limit
def touched(start, last, width):
    return list(range(start // width, limit(last + 1, width)))

# buckets.py
def limit(end, w):
    return TODO""",
         ('end // w + 1', '(end - 1) // w', '-(-end // w)', 'end // w')),

    Case('ballot', 'A',
         'Ranks must put the highest score first and break ties in favour of whoever '
         'signed up first. Signup numbers are unique positive integers, increasing over time.',
         """# awards.py
from ranking import key
def podium(rows):
    pairs = [(points, -signup) for signup, points in rows]
    return [-n for _, n in sorted(pairs, key=key, reverse=True)[:3]]

# ranking.py
def key(pair):
    p, n = pair
    return TODO""",
         ('(p, n)', '(p, -n)', '(-p, n)', '(-p, -n)')),

    Case('thermal', 'D',
         'The high five bits in a byte are a signed two’s-complement temperature. '
         'The low three bits contain independent status flags. Decode every temperature exactly.',
         """# reader.py
from decode import signed
def temperature(byte):
    return signed(byte >> 3)

# decode.py
def signed(field):
    return TODO""",
         ('field - 16 if field >= 16 else field', 'field - 32 if field > 16 else field',
          'field - 32 if field >= 15 else field', '(field ^ 16) - 16')),

    Case('ledger', 'B',
         'Each amount is in whole cents. Charge 7% on the entire invoice, rounding '
         'up any fractional cent once. Invoices have nonnegative totals including zero.',
         """# invoice.py
from levy import cents
def due(items):
    subtotal = sum(items)
    return subtotal + cents(7 * subtotal + 50)

# levy.py
def cents(scaled):
    return TODO""",
         ('scaled // 100', '(scaled + 49) // 100', '(scaled + 50) // 100',
          '(scaled - 50) // 100 + 1')),

    Case('marquee', 'B',
         'Show exactly the rows whose zero-based display numbers run from first through '
         'last inclusive. The original feed is oldest first, the display is newest first. '
         'Indices are valid and first <= last.',
         """# screen.py
from feeds import span
def visible(feed, first, last):
    low, high = span(len(feed), first, last)
    return feed[low:high][::-1]

# feeds.py
def span(n, i, j):
    return TODO""",
         ('(n - j, n - i + 1)', '(n - j - 1, n - i)', '(n - j - 1, n - i - 1)',
          '(n - j, n - i)')),

    Case('occupancy', 'D',
         'Count rooms occupied at integer time t. A room is occupied from arrival '
         'inclusive through departure exclusive. Arrivals and departures can coincide.',
         """# hotel.py
from timelines import count
def occupied(stays, t):
    arrivals = sorted(a for a, d in stays)
    departures = sorted(d for a, d in stays)
    return count(arrivals, t + 1) - count(departures, t + 1)

# timelines.py
from bisect import bisect_left, bisect_right
def count(times, pivot):
    return TODO""",
         ('bisect_right(times, pivot)', 'bisect_left(times, pivot - 1)',
          'bisect_right(times, pivot + 1)', 'bisect_left(times, pivot)')),

    Case('paint', 'A',
         'For each palette slot use its local value if present, otherwise inherit. '
         'A local None explicitly clears a slot. Zero is a valid shade. '
         'Inherited shades are available for every slot.',
         """# palette.py
from overrides import choose
def resolve(local, inherited):
    return [choose(i in local, local.get(i), shade)
            for i, shade in enumerate(inherited)]

# overrides.py
def choose(found, value, default):
    return TODO""",
         ('value if found else default', 'value if value is not None else default',
          'value or default', 'default if found else value')),

    Case('duty', 'C',
         'At shift zero, crew entry zero is on duty. Advance one place per shift, '
         'wrapping around. Negative shifts refer to the past. The crew is nonempty.',
         """# rota.py
from dial import index
def on_call(crew, shift):
    clockwise = list(reversed(crew))
    return clockwise[index(len(crew), shift + 1)]

# dial.py
def index(size, tick):
    return TODO""",
         ('(tick - 1) % size', '(1 - tick) % size', '(-tick) % size', '(tick + 1) % size')),

    Case('relays', 'D',
         'Each relay stores the total active signal as two disjoint bit masks, '
         'one for each rack. Report the bits that changed state between two samples, '
         'ignoring moves from one rack to the other.',
         """# monitor.py
from masks import changed
def differences(old, new):
    left0, right0 = old
    left1, right1 = new
    return changed(left0, left1, right0, right1)

# masks.py
def changed(a, b, c, d):
    return TODO""",
         ('(a ^ b) | (c ^ d)', '(a | b) ^ (c | d)', '(a | c) & (b | d)',
          '(a | c) ^ (b | d)')),

    Case('arches', 'C',
         'The city charges one toll for each complete group of three arches crossed '
         'on a single trip. Each nonempty path lists its starting plaza followed by one '
         'plaza per arch. Partial groups expire at the end of each trip.',
         """# routes.py
from fares import groups
def bill(paths):
    return sum(groups(len(path) + 1) for path in paths)

# fares.py
def groups(n):
    return TODO""",
         ('n // 3', '(n - 1) // 3', '(n - 2) // 3', '(n + 1) // 3')),

    Case('salinity', 'B',
         'The input is tenths of a degree above a reference and can be negative. '
         'Return the nearest whole degree, with exact half ties rounded away from zero.',
         """# sensor.py
from rounding import magnitude
def reading(tenths):
    sign = -1 if tenths < 0 else 1
    return sign * magnitude(abs(tenths) * 2)

# rounding.py
def magnitude(raw):
    return TODO""",
         ('(raw + 9) // 20', '(raw + 10) // 20', 'round(raw / 20)', '(raw + 12) // 20')),

    Case('manifest', 'A',
         'Separate fields at the first equals sign only. Keep values verbatim, including '
         'other equals signs and spaces. A bare name means True and an explicitly empty '
         'value means the empty string. Names are nonempty.',
         """# records.py
from fields import value
def parse(field):
    name, separator, rest = field.partition('=')
    return name, value(rest, separator)

# fields.py
def value(tail, mark):
    return TODO""",
         ('tail if mark else True', 'tail or True', 'tail.strip() if mark else True',
          "tail.split('=')[0] if mark else True")),
)


EXAMPLES = {
    'caption': 'touched(0, 3, 4) == [0]',
    'ballot': 'podium([(4, 5), (1, 5), (2, 3), (3, 9)]) == [3, 1, 4]',
    'thermal': 'temperature(131) == -16',
    'ledger': 'due([35, 65]) == 107',
    'marquee': "visible('abcdef', 1, 3) == 'edc'",
    'occupancy': 'occupied([(1, 3), (1, 4), (3, 5)], 3) == 2',
    'paint': 'resolve({0: None, 1: 0}, [7, 8, 9]) == [None, 0, 9]',
    'duty': "on_call('ABCDE', -1) == 'E'",
    'relays': 'differences((1, 2), (2, 0)) == 1',
    'arches': 'bill([[1, 2, 3], [4, 5, 6, 7]]) == 1',
    'salinity': 'reading(-25) == -3',
    'manifest': "parse('u=') == ('u', '')",
}
