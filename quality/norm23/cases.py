"""Fresh expression completions. Only name, parameters and specification enter the prompt.

Each reference generates expected results from explicit inputs. The separate tests
check every expectation with an independently written, worker-compatible expression.
"""


def task(name, params, spec, broken, inputs, reference):
    cases = [(list(args), reference(*args)) for args in inputs]
    return name, params, spec, broken, cases[:2], cases[2:]


def lists(*rows):
    return [(row,) for row in rows]


def spare(n, size):
    while n % size or n // size % 2 == 0:
        n += 1
    return n


def tail(text):
    out = ''
    for c in reversed(text):
        if not c.isdigit():
            break
        out = c + out
    return out.lstrip('0') or ('0' if out else '')


def end_score(xs):
    left = right = 0
    while left < len(xs) and xs[left] == 0:
        left += 1
    while right < len(xs) - left and xs[-1-right] == 0:
        right += 1
    return left + right


def backtrack(steps):
    seen = {0}
    hits = pos = 0
    for step in steps:
        pos += step
        if pos in seen:
            hits += 1
        seen.add(pos)
    return hits


def choose(xs, goal):
    best = None
    for x in xs:
        if x >= 0 and (best is None or abs(x-goal) <= abs(best-goal)):
            best = x
    return -1 if best is None else best


def first_short(xs, width):
    for i in range(len(xs)):
        if sum(xs[i:i+width]) < 0 and i + width <= len(xs):
            return i
    return -1


def rolling(text):
    result = ''
    for c in text:
        if c == '.':
            result = ''
        elif c != ' ':
            result += c
    return result.lower()


def tails(xs):
    best, score = 0, 0
    for x in reversed(xs):
        score += x
        best = max(best, score)
    return best


DEV = (
    task('odd_pallet', 'n, size',
         'Return the smallest integer at least n divisible by size with an odd quotient. n is nonnegative and size positive.',
         '(n + size - 1) // size * size',
         [(8,4),(5,3),(0,7),(2,2),(3,1),(1,8),(4,3),(14,4),(20,5),(79,9),(21,3),(102,17)],
         spare),
    task('suffix_code', 'text',
         'In ASCII text, extract the trailing run of digits as a string without leading zeros. Return "0" for an all-zero run or "" if absent.',
         '"".join(c for c in text if c.isdigit())',
         lists('r0f007','0000','', 'a','0','001a','78','a7b4','404x03','a004 ',' 090','abc0100'),
         tail),
    task('end_blanks', 'xs',
         'Count the zeros trimmed by removing all leading and trailing zeros from a list of integers. Count each index at most once.',
         'xs.count(0)',
         lists([0,3,0,4,0],[1,0,0,1],[],[0],[0,0],[5],[-1,0],[0,2],[3,0,0],[0,0,-1,0],[0,0,0,0],[0,-2,0,0,-3]),
         end_score),
    task('revisited', 'steps',
         'Start at zero and apply the signed integer steps. Count steps landing at a position visited earlier, including the start. Count every revisit.',
         'sum(sum(steps[:i+1]) == 0 for i in range(len(steps)))',
         lists([2,3,-3],[1,0,0],[],[0],[3],[-2,2],[-1,1,-1,1],[0,0,0],[3,-2,1,-2],[8,-3,-5,8],[-2,0,0,2],[2,1,2,1]),
         backtrack),
    task('nearest_offer', 'xs, goal',
         'Return the nonnegative integer in xs closest to goal. On equal distance prefer the last occurrence. Return -1 if none.',
         'min((x for x in xs if x >= 0), default=-1)',
         [([3,7],5),([8,2,9],8),([],4),([-1,-2],0),([6,4],5),([0,-1],-3),([5,2,5],3),
          ([9,1,9],5),([0,8,4],3),([-8,5,2],-9),([2,4,6],5),([0],0)],
         choose),
    task('deficit_start', 'xs, width',
         'Return the earliest zero-based start of a full window of width consecutive integers in xs with negative sum. Width is positive. Return -1 if none.',
         'next((i for i,x in enumerate(xs) if x < 0), -1)',
         [([2,-3],2),([-1,3],2),([],1),([-1],2),([-2],1),([0,0],1),([1,-1],2),
          ([4,-3,-2],2),([3,0,-4],3),([2,-1,-1,1],3),([4,0,-1],2),([0,-3,-3],2)],
         first_short),
    task('leaf_token', 'text',
         'Return everything after the last dot, or the entire string if no dot. Remove every space from that part and lowercase it.',
         'text.split(".")[-1].strip().lower()',
         lists('v1.A B','X Y Z','', '.', 'OK.', 'A..B', ' abc', 'X.   ', 'X . r  S ', '.2.Y3', 'A.B.C', '... _ F'),
         rolling),
    task('closing_gain', 'xs',
         'Return the largest sum of a contiguous suffix of the integer list xs. Allow the empty suffix worth zero.',
         'max(0, sum(xs))',
         lists([-5,2,1],[3,-8,5],[],[-4],[1],[0],[-2,-3],[7,-1],[1,-5,1,-3],[0,0,3],[8,-7,4,-1],[-8,9,-4]),
         tails),
    task('diagonal_tax', 'rows',
         'Each row is an integer pair [x,y]. Sum the absolute x values where x and y are nonzero, have opposite signs and equal magnitude.',
         'sum(abs(x) for x,y in rows if x*y < 0)',
         lists([[2,-3],[-4,4]],[[1,-2]],[],[[0,0]],[[3,3]],[[-2,-2]],[[0,-1],[-1,0]],
               [[3,-3],[3,-3]],[[-7,7],[8,-8]],[[1,1],[-1,-1],[1,-1]],[[-3,2],[5,-7]],[[15,-15],[-15,15]]),
         lambda rows: sum(abs(x) for x,y in rows if x == -y)),
    task('common_bundles', 'xs, ys',
         'For each distinct integer in both lists pair occurrences one-to-one across the lists. Return the total number of pairs.',
         'len(set(xs).intersection(ys))',
         [([2,2],[2,2,2]),([1,1,2,2],[1,1,2]),([],[]),([2],[]),([],[2]),([0],[0]),([1,1],[1]),
          ([1,2],[2,3]),([-2,0,0],[-2,-2,0,0]),([8,9],[1,3]),([4,3,4],[3,4,4]),([0,1,2],[2,1,0])],
         lambda xs,ys: sum(1 for i,x in enumerate(xs) if xs[:i].count(x) < ys.count(x))),
    task('folded_index', 'n, width',
         'For a nonnegative integer n, positions repeatedly bounce 0,1,...,width-1,width-2,...,1,0,1,... without pausing. Return the position after n steps from zero. Width is at least 2.',
         'n % width',
         [(4,4),(6,4),(0,3),(1,2),(2,2),(3,2),(3,4),(5,4),(10,5),(7,6),(16,9),(103,8)],
         lambda n,width: (list(range(width))+list(range(width-2,0,-1)))[n%(2*width-2)]),
    task('late_hours', 'start, stop',
         'For integer hours 0 through 23, count hours from start inclusive to stop exclusive falling before 6 or at least 22. Wrap midnight if stop < start. Equal endpoints mean zero.',
         'sum(h < 6 or h >= 22 for h in range(start,stop))',
         [(22,6),(17,2),(0,0),(4,4),(0,6),(6,22),(21,23),(5,7),(23,0),(3,1),(20,5),(7,8)],
         lambda start,stop: sum((h-start)%24 < (stop-start)%24 for h in [0,1,2,3,4,5,22,23])),
)


def quote_cost(n, pack, price):
    paid = 0
    for i in range(1,n+1):
        if i % (pack+1):
            paid += price
    return paid


def repeated_vowels(word):
    seen = set()
    duplicates = set()
    for c in word.lower():
        if c in 'aeiou':
            if c in seen:
                duplicates.add(c)
            seen.add(c)
    return ''.join(sorted(duplicates))


def puzzle(xs, target):
    count = 0
    for i in range(len(xs)):
        for j in range(i+2,len(xs)):
            if xs[i]+xs[j] == target:
                count += 1
    return count


def burst(xs):
    count = 0
    for i,x in enumerate(xs):
        if x > 0 and (i == 0 or xs[i-1] <= 0):
            count += 1
    return count


def tags(text):
    result = []
    for part in text.split(','):
        if part.strip().lower() not in result and part.strip():
            result.append(part.strip().lower())
    return '|'.join(sorted(result))


def seat_distance(a, b, total):
    for d in range(total):
        if b in ((a+d)%total,(a-d)%total):
            return d


def max_band(rows):
    high = -1
    for lo, hi in rows:
        if lo <= hi and hi-lo+1 > high:
            high = hi-lo+1
    return max(0, high)


def overflow(xs, cap):
    level = total = 0
    for x in xs:
        if level+x > cap:
            total += level+x-cap
        level = min(cap,level+x)
    return total


TEST = (
    task('free_item_bill', 'n, pack, price',
         'For every group of pack paid items get one free item. All items cost price. Return the minimum bill for exactly n items including freebies. Free items earn nothing. pack is positive and price is nonnegative.',
         '(n - n // pack) * price',
         [(6,3,5),(1,1,3),(0,5,1),(4,3,8),(3,3,2),(2,1,9),(10,2,5),(10,1,0),(13,4,11),(8,2,3),(17,6,4),(7,10,4)],
         quote_cost),
    task('echo_vowels', 'word',
         'Return in alphabetical order the distinct vowels appearing at least twice in word, as one lowercase string. Ignore case and use only aeiou.',
         '"".join(c for c in "aeiou" if word.count(c) >= 2)',
         lists('Aa', 'IeiE', '', 'xyz','a','AEIOU','aaaa','OooAAAAee','uUuiii','yY!y','X.1E?e','uAEIOaeiou'),
         repeated_vowels),
    task('separated_pairs', 'xs, target',
         'Count pairs of indices i < j with at least one intervening index and xs[i] + xs[j] equal to target. Values are integers and may repeat.',
         'sum(a+b == target for i,a in enumerate(xs) for b in xs[i+1:])',
         [([2,3],5),([1,1,1],2),([],0),([0],0),([4,8,5],9),([-1,3,1],0),([0,0,0,0],0),
          ([2,3,2,3,2],5),([2,1,3],0),([-2,-1,-2,-1],-3),([5,7,4,5],10),([1,2,3,4,5],6)],
         puzzle),
    task('positive_bursts', 'xs',
         'Count maximal runs of one or more strictly positive consecutive integers in xs. Each zero or negative reading breaks a run.',
         'sum(x > 0 for x in xs)',
         lists([1,3,0,4],[4,5],[],[0],[-4],[5],[0,3,0],[-1,4,-1,4],[1,0,1,0,1],[-2,-1],[3,3,3,3],[1,2,-4,0,7,8]),
         burst),
    task('canonical_tags', 'text',
         'Split text at commas, trim each field, discard empty fields, then lowercase, deduplicate and sort the tags. Join with vertical bars.',
         '"|".join(sorted(t.strip().lower() for t in text.split(",") if t.strip()))',
         lists('b,A,b',' X , x ','',' , , ','x',',ab','A,,b,,C','zz,a,x','foo Bar,FOO BAR',' b ,a , B ', 'a,,a,A,', 'x  y,x y'),
         tags),
    task('round_table', 'a, b, total',
         'Seats numbered zero through total-1 form a circle. Return the minimum number of other seats strictly between seats a and b along either arc. Return zero for identical seats.',
         'max(0,abs(a-b)-1)',
         [(0,6,7),(7,1,9),(0,0,1),(2,2,6),(0,1,2),(1,3,4),(0,3,6),(3,1,8),(5,0,6),(10,3,13),(1,2,9),(7,3,8)],
         lambda a,b,total: max(0,seat_distance(a,b,total)-1)),
    task('widest_band', 'rows',
         'Rows are inclusive integer ranges [lo,hi]. Ignore reversed ranges. Return the largest count of integers in one valid range, or zero if absent.',
         'max((hi-lo for lo,hi in rows), default=0)',
         lists([[1,4],[2,9]],[[2,2]],[],[[4,3]],[[-4,0]],[[0,-1],[-2,-2]],[[2,5],[6,3]],[[0,0],[0,0]],
               [[0,1],[1,2]],[[5,1],[3,-8]],[[-7,-2],[-3,2]],[[8,9],[-4,4],[1,2]]),
         max_band),
    task('reservoir_loss', 'xs, cap',
         'A tank of nonnegative capacity cap starts empty. Add each nonnegative integer in xs, discarding any excess immediately. Return the total discarded across all additions.',
         'sum(max(0,x-cap) for x in xs)',
         [([2,2],3),([4,6],5),([],0),([0,0],0),([4],0),([7],5),([2,3],5),
          ([1,1,1,1],2),([0,3,0],4),([2,4,8],3),([7,2,3],7),([31,22,9],100)],
         overflow),
    task('negated_terms', 'text',
         'Space-separated tokens are signed decimal integers or a single dash. Sum only negative numbers, excluding standalone dashes. Empty text yields zero.',
         'sum(int(t) for t in text.split() if t != "-")',
         lists('4 - -5','-1 2 3 -4','','-','- -','-0','+5 -2','-10 -10','1 2 3','   -2    8  ','-07 0 3','+0 -0001 -'),
         lambda text: sum(int(t) for t in text.split() if t.startswith('-') and len(t)>1)),
    task('record_lows', 'xs',
         'Count strict new lows after the first reading. A new low is an integer smaller than every earlier reading. Empty lists give zero.',
         'sum(x < prev for prev,x in zip(xs,xs[1:]))',
         lists([1,4,2],[3,1,5,1],[],[2],[2,2],[1,2],[2,1],[5,4,3,2],[-1,0,-2],[4,4,0,-1,2,0],[5,1,0,1,-1],[0,-1,0,-1]),
         lambda xs: sum(min(xs[:i+1]) != min(xs[:i]) for i in range(1,len(xs)))),
    task('lattice_rows', 'lo, hi, step',
         'Count multiples of positive step in the inclusive integer interval lo through hi, excluding zero. Return zero when lo exceeds hi.',
         'sum(x % step == 0 for x in range(lo,hi+1))',
         [(-5,5,2),(0,0,3),(3,1,2),(-7,-1,3),(3,3,3),(4,4,5),(1,5,1),
          (-4,-4,2),(-1,1,4),(0,8,4),(-10,0,5),(-13,11,3)],
         lambda lo,hi,step: max(0,hi//step - (lo-1)//step - int(lo <= 0 <= hi))),
    task('second_mark', 'rows',
         'Each row is [id, mark] with integers. Return the smallest id with the second highest distinct mark, or -1 if fewer than two distinct marks.',
         'min((i for i,m in rows if m == max(v for _,v in rows)), default=-1)',
         lists([[1,7],[2,8]],[[1,4]],[],[[3,7],[2,7]],[[2,8],[3,4],[1,4]],[[8,-3],[3,-4],[2,-9]],
               [[3,0],[8,4],[7,4]],[[2,5],[5,8],[6,1]],[[0,5],[3,8]],[[2,0],[1,-3],[4,-3]],
               [[5,2],[4,2],[3,1],[2,0]],[[0,-8],[1,-1],[2,-3],[3,-3]]),
         lambda rows: min((i for i,m in rows if len({v for _,v in rows if v>m})==1),default=-1)),
)
