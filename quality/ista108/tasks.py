"""Authored comparison prompts. Only schedule() goes to the Jetson."""
from itertools import permutations
from chat.specialists import select
from portability.workflows import guided

CONDITIONS = ('direct', 'guided', 'short')
LIMIT = 768
CHOICE = 'Choose one option. Reply with only its uppercase letter. No punctuation or explanation.'
NUMBER = 'Reply with only the integer in decimal notation. No punctuation or explanation.'

DEV = {
    'splice': ('patch', """A Python caller replaces the half-open span [lo, hi) in a byte buffer. An old nonnegative offset p before lo stays fixed. Inside the removed span return None. Offsets at or after hi shift by the size change. For an insertion (lo == hi) shift p == lo too. Which return expression will implement the function correctly for every valid input? n is the new span length.
A  p if p <= lo else None if p < hi else p + n - (hi-lo)
B  p if p < lo else None if p < hi else p + n - (hi-lo)
C  p if p < lo else None if p <= hi else p + n - (hi-lo)
D  p if p < lo else None if p < hi else p + n - (hi-lo) - 1"""),
    'mean': ('math', """Two teams together averaged 46 parcels per worker on Monday. On Tuesday the same 8 workers of team Lime each packed 7 more parcels than on Monday and all other workers each packed 2 fewer than on Monday. The combined mean rose to 47. The workforce was unchanged. How many workers were there in total?"""),
    'rack': ('logic', """How many orderings of six distinct cards J K L M N P in one row put J somewhere left of M, K immediately right of N, and exactly two cards between L and P?"""),
    'streak': ('patch', """A Python caller reads retry events sorted by nondecreasing tick. Implement a function to group each tick t with the current group if it is at most 4 ticks after that group's FIRST tick. The first tick already started a group. start and prev are the first and last ticks in the current group. Which update is correct before appending t and setting prev = t? Opening starts a new group.
A  if t - prev > 4, open and set start = t
B  if t - start >= 4, open and set start = t
C  if t - start > 4, open. Always set start = t
D  if t - start > 4, open and set start = t only when opening"""),
    'dye': ('math', """A tank holds 120 litres of a 40 percent dye solution. Remove 30 litres, replace with water, and mix thoroughly. Then remove an unknown number of litres, replace with pure dye and mix again. The final dye percentage is 51. Calculate the number of litres removed the second time."""),
    'ferry': ('logic', """Find the minimum total cost to reach island 9 from island 0. You can jump forward by 1 or 3 islands, never two 3-jumps consecutively. Landing costs on islands 1 through 9 respectively are 5, 2, 7, 4, 9, 1, 8, 2, 6. Exactly one landing BEFORE island 9 is free, chosen by you."""),
    'cache': ('patch', """Implement a Python function that merges two chronological lists old and new of (key, revision) pairs. The caller needs keys in order of FIRST appearance across old then new. For each key keep the LAST revision, even if lower. No input mutation. Which expression works for all lists of string keys and integer revisions?
A  list(dict(old + new).items())
B  list(dict(new + old).items())
C  sorted(dict(old + new).items())
D  list(dict(reversed(old + new)).items())"""),
    'tickets': ('math', """A fair die is rolled twice. Given that at least one roll is 5 or 6, what is the probability that the sum is exactly 9? Write the fraction in lowest terms and return the denominator only."""),
    'beads': ('logic', """Count the number of sequences of length 7 over A, B and C with exactly two Cs. No two identical symbols may be adjacent, and the first and last symbols must differ."""),
    'boundary': ('patch', """Implement a Python function returning the first list index whose integer is strictly greater than q, or len(xs) if absent. xs is nondecreasing. Start lo = 0, hi = len(xs). While lo < hi use m = (lo+hi)//2. Return lo at the end. Choose the loop update that always terminates and satisfies this caller even with duplicates.
A  if xs[m] >= q set hi = m, else lo = m+1
B  if xs[m] > q set hi = m-1, else lo = m+1
C  if xs[m] <= q set lo = m+1, else hi = m
D  if xs[m] <= q set lo = m, else hi = m"""),
    'taxi': ('math', """Two couriers start at opposite ends of a 168 km road. They ride toward each other at constant speeds in the ratio 3 to 5. The faster rider starts 24 minutes later. They meet exactly 2 hours after the slower rider starts. Calculate the faster rider's speed in km per hour."""),
    'locks': ('logic', """How many subsets of the numbers 1 through 10 inclusive contain exactly four numbers, have an even sum, and contain no consecutive numbers?"""),
}

# Separate confirmation problems. Keep them out of both development bundles.
RESERVE = {
    'suffix': ('patch', """Implement a Python function stripping exactly one trailing copy of a nonempty suffix s from x when present. The caller needs x unchanged on no match. Which expression works for all strings?
A  x.rstrip(s)
B  x[:-len(s)] if x.endswith(s) else x
C  x.replace(s, '', 1)
D  x.split(s)[0]"""),
    'quota': ('math', """In a club the ratio of painters to sculptors is 5 to 3. Six painters leave and six sculptors join, making the groups equal. Calculate the original number of painters."""),
    'relay': ('logic', """How many orderings of G H I J K U have G before I, U immediately after H and J next to neither G nor I?"""),
    'window': ('patch', """Implement a Python function counting length-k contiguous slices that include position p in a length-n list, with 1 <= k <= n and 0 <= p < n. The caller uses zero-based positions. Which expression always works?
A  min(p,n-k)-max(0,p-k+1)
B  min(p,n-k+1)-max(0,p-k)+1
C  min(k,p+1)
D  min(p,n-k)-max(0,p-k+1)+1"""),
    'marbles': ('math', """Draw two marbles without replacement from five gold and four green. Given that at least one is green, find the probability both are green. Return the numerator in lowest terms."""),
    'plates': ('logic', """How many subsets of size three drawn from the integers 2 through 12 inclusive have a sum divisible by 4 and contain no two consecutive numbers?"""),
}


def schedule(bank=DEV):
    jobs = []
    orders = list(permutations(CONDITIONS))
    for i, (name, (kind, stem)) in enumerate(bank.items()):
        question = stem + '\n' + (CHOICE if kind == 'patch' else NUMBER)
        profile = select(question, format_hint=True, trial=True)
        if not profile or not guided(question).startswith(question+'\n\n'):
            raise ValueError('No guidance for '+name)
        for arm in orders[i % len(orders)]:
            jobs.append(dict(name=name, kind=kind, arm=arm, limit=LIMIT, budget=512 if arm=='short' else 0,
                             profile=profile['key'] if arm!='direct' else None,
                             prompt=question if arm=='direct' else guided(question)))
    return jobs
