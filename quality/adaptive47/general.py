"""Round 47 reasoning questions. Export only GENERAL to model clients."""
from fractions import Fraction
from itertools import combinations, permutations, product
from math import comb


def _question(key, group, text):
    return dict(id=key, group=group, prompt=text + "\n\nReply with one integer in decimal digits only, with no leading zeros or other text.")


GENERAL = [
    _question("stars", "logic", """Exactly three of seven tiles numbered 1 through 7 carry a star. Each of the four lines below contains two statements. Exactly one statement on each line is true.
- Tile 2 has a star. Tiles 1 and 6 both have stars.
- At least one of tiles 6 and 7 has a star. Tile 3 has a star.
- Tiles 4 and 7 both have stars. Tiles 1 and 6 have the same status (both starred or both blank).
- Tile 2 is blank. At least one of tiles 1 and 7 has a star.
What three-digit number do you get by writing the starred tile numbers in increasing order?"""),
    _question("ferry", "order", """A fresh seven-seat ferry departs at minute 6 and every 12 minutes thereafter. Groups join a single queue in the order listed below. Each pair gives the arrival minute and group size.
(0,4), (6,2), (6,3), (8,5), (17,2), (18,1), (19,6), (31,1), (42,4), (43,3)
At each departure, include arrivals at that very minute before boarding. Board whole groups from the front until the queue empties or the next group cannot fit. Nobody may pass that group. All waiting groups stay in order for the next ferry. Each person's wait is the departure minute of their ferry minus their arrival minute. What is the sum of all individual waits in minutes?"""),
    _question("marbles", "quantity", """Bag A holds 5 red and 3 blue marbles. Bag B holds 2 red and 5 blue. Draw two marbles uniformly without replacement from A and put both in B without looking. Mix B and draw three marbles uniformly without replacement from B. The three drawn from B contain exactly two red marbles. Given this observation, what is the probability that the two transferred from A had different colors? Express that probability as a fraction in lowest terms and report only its denominator."""),
    _question("lanterns", "exact", """A ring has 14 equally spaced hooks numbered clockwise from 1 through 14. Hang four identical lanterns on four distinct hooks. No two occupied hooks may be adjacent or diametrically opposite. Exactly one unordered pair of occupied hooks must be two steps apart along the shorter arc, with one hook in between. How many different sets of occupied hook numbers are possible? Rotations and reflections count separately whenever they change the set."""),
    _question("shelf", "logic", """Arrange six different books A, B, C, D, E and F in a row, one per position numbered 1 through 6 from left to right.
- A is two positions to the right of B.
- E is somewhere to the left of A and F is somewhere to the right of A.
- Exactly one of these two statements is true. C is to the left of B. D is to the left of E.
- The sum of the positions of B and D is one less than the sum of the positions of E and F.
What six-digit number gives the positions of A, B, C, D, E and F in that letter order?"""),
    _question("glaze", "order", """Five pots need glazing by one artist, then air drying. For each pot the three numbers are the earliest minute glazing can start, the minutes glazing takes, and the minutes of drying required after glazing.
A (0,7,10), B (4,6,18), C (6,4,11), D (12,7,13), E (15,5,4)
The artist can work in any order, glazing one pot at a time without interruption, and may wait. Drying starts immediately, needs no artist and can overlap any glazing or drying. Switching pots takes no time. What is the earliest minute at which all five pots can be dry?"""),
    _question("dye", "quantity", """Two vats A and B initially hold 24 and 16 liters of colored liquid respectively, with 316 grams of dissolved dye in total. Pour 8 liters from A into B, then 12 liters from B into A, then 7 liters from A into B. Each vat is perfectly mixed before each pour. Volumes add exactly and no liquid or dye is lost. At the end A contains 170 grams of dye. How many grams of dye were in A initially?"""),
    _question("mural", "exact", """Fill a straight 42-unit strip exactly with whole panels, with no gaps or overlaps. Four panel types are available in unlimited quantities.
A has width 3 and scores 14 points.
B has width 5 and scores 17 points.
C has width 4 and scores 21 points.
D has width 9 and scores 29 points.
Use at most nine panels in total, including at least one A. The number of C panels cannot exceed twice the number of B panels. Add the individual scores and award a single bonus of 6 points if there are at least two D panels. What is the highest possible total score?"""),
]


def _digits(values):
    return int(''.join(map(str, values)))


def expected(key: str) -> int:
    """Local grader only. Unpack singleton solutions to reject ambiguous clues."""
    if key == "stars":
        solutions = []
        for tiles in combinations(range(1, 8), 3):
            a, b, c, d, _, f, g = (i in tiles for i in range(1, 8))
            # Inequality of truth values means exactly one statement is true.
            if (b != (a and f) and (f or g) != c
                    and (d and g) != (a == f) and (not b) != (a or g)):
                solutions.append(tiles)
        only, = solutions
        return _digits(only)
    if key == "ferry":
        # Keep each group at the head until its entire party can board.
        departure, seats, total = 6, 7, 0
        for arrival, size in [(0, 4), (6, 2), (6, 3), (8, 5), (17, 2),
                              (18, 1), (19, 6), (31, 1), (42, 4), (43, 3)]:
            while arrival > departure or size > seats:
                departure += 12
                seats = 7
            seats -= size
            total += size * (departure - arrival)
        return total
    if key == "marbles":
        # Every pair of subsets has the same probability. Count ways by
        # transferred reds, then choose two reds and a blue from the new B.
        ways = [comb(5, r) * comb(3, 2-r) * comb(2+r, 2) * (7-r) for r in range(3)]
        return Fraction(ways[1], sum(ways)).denominator
    if key == "lanterns":
        total = 0
        for hooks in combinations(range(14), 4):
            distances = [min(b-a, 14-(b-a)) for a, b in combinations(hooks, 2)]
            if 1 not in distances and 7 not in distances and distances.count(2) == 1:
                total += 1
        return total
    if key == "shelf":
        only, = ((a, b, c, d, e, f) for a, b, c, d, e, f in permutations(range(1, 7))
                 if a == b + 2 and e < a < f and (c < b) != (d < e)
                 and b + d + 1 == e + f)
        return _digits(only)
    if key == "glaze":
        def finish(order):
            # In a fixed order extra waiting cannot make any pot dry sooner.
            artist = ready = 0
            for start, work, dry in order:
                artist = max(artist, start) + work
                ready = max(ready, artist + dry)
            return ready

        pots = [(0, 7, 10), (4, 6, 18), (6, 4, 11), (12, 7, 13), (15, 5, 4)]
        return min(map(finish, permutations(pots)))
    if key == "dye":
        # Track fractions of the initial dye from each vat that finish in A.
        # Each pour moves one third, then one half, then one quarter of its source.
        from_a = (1 - Fraction(1, 3) + Fraction(1, 6)) * Fraction(3, 4)
        from_b = Fraction(1, 2) * Fraction(3, 4)
        mass = (170 - 316 * from_b) / (from_a - from_b)
        if mass.denominator != 1 or not 0 <= mass <= 316:
            raise ValueError("Invalid initial dye mass")
        return mass.numerator
    if key == "mural":
        return max(14*a + 17*b + 21*c + 29*d + (6 if d >= 2 else 0)
                   for a, b, c, d in product(range(10), repeat=4)
                   if 3*a + 5*b + 4*c + 9*d == 42 and a + b + c + d <= 9
                   and a >= 1 and c <= 2*b)
    raise KeyError(key)
