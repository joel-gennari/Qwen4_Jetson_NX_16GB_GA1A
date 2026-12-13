"""Public Round 47 requests. Keep all examples and reference logic off the client."""
from quality.decomp45.tasks import task


TASKS = [
    task("tabs", "state", "selected(events)", """Closing a tab sometimes selects the wrong document. Return the final active tab ID, or integer 0 if empty. Start empty and replay up to 24 integer pairs [op, id] in order. IDs are 1 to 8.
# window.py
# 1 opens a missing tab immediately to the right of the active one (first
# position if empty) or keeps an existing tab in place. Activate it either way.
# 2 closes a tab. If active, select its right neighbor, falling back to left.
# 3 moves a tab to the far left without changing which ID is active.
# Ignore 2 and 3 for absent tabs.
render(selected(history))"""),
    task("printers", "optimization", "finish(jobs, setup)", """Return the earliest integer minute when all print jobs can be finished. Both printers are idle at minute 0. Assign each job to either printer. Each printer prints its assigned jobs sequentially in input order. The printers can run concurrently. Each job is [ink, minutes_a, minutes_b]. Use the duration for the assigned printer. On each printer add setup minutes before a job whose ink differs from that printer's previous job. The first job on each printer needs no setup. Return 0 for no jobs.
# spool.py
eta = finish(queue, flush_minutes)
There are at most 10 jobs. All inputs are integers with ink 1 to 3, durations 1 to 15 and setup 0 to 8."""),
    task("strip", "constraints", "layouts(clues, total)", """Count compatible light patterns for a straight strip. Each position has a lamp that is on or off. clues[i] reports the number of lit lamps among i and its immediate neighbors including i itself. Ignore positions beyond the ends. A clue of -1 means the reading is unknown, with the lamp still present. Exactly total lamps must be lit. Count each distinct assignment once as an integer and return 0 if impossible.
# lights.py
candidates = layouts(readouts, active)
There are 1 to 10 integer clues from -1 through 3. total is an integer between 0 and the strip length inclusive."""),
    task("invoice", "arithmetic", "adjustment(lines, rate)", """Return the signed rounding adjustment in whole cents for reconciling line items. Follow reconciliation.py even for returns. lines contains up to 18 signed integer amounts from -500 to 500 cents. rate is a whole percentage from 0 to 100.
# reconciliation.py
# For an amount x, the exact surcharge in cents is x * rate / 100.
# Round to the nearest cent, resolving exact halves AWAY from zero.
# Add the adjustment to the sum of individually rounded surcharges so
# it equals the surcharge on the sum of the amounts, rounded just once.
delta = adjustment(items, percent)
An empty invoice has adjustment 0."""),
    task("packets", "state", "received(stream, capacity)", """The progress meter includes packets waiting behind a gap. Return the integer count of packets actually delivered. Process the stream in order. Packet numbers are integers 1 to 16 and can repeat. At most 28 arrivals, capacity is an integer 0 to 6.
# reader.py
# Start expecting packet 1 with an empty buffer. On arrival of the expected
# packet deliver it immediately even when full. Advance the expected number
# by one for each delivery and drain consecutive buffered packets immediately.
# Ignore delivered or buffered duplicates. Buffer other arrivals if space
# permits, otherwise discard the arrival. A discarded packet can arrive again.
progress = received(arrivals, slots)
Return 0 when nothing was delivered."""),
    task("marquee", "optimization", "border_score(grid, cost)", """Return the maximum integer net score of one rectangular outline aligned to the grid. Choose at least two rows and two columns, contiguous in each dimension. Sum every boundary cell once, including corners, and subtract cost per boundary cell. Interior cells contribute nothing. A value of -1 forbids the cell on the boundary but is allowed inside. An outline is mandatory even for negative scores. Return -999 if no outline is possible.
# signs.py
points = border_score(values, wiring)
grid is a rectangular list of lists with 1 to 6 rows and 1 to 6 columns. All values are integers from -1 through 9. cost is an integer from 0 to 6."""),
    task("lineup", "constraints", "opening(n, rules)", """Choose the first performer of a complete valid show. Performers numbered 1 through n appear exactly once each. Return the smallest possible integer ID in first position, or -1 if no complete show satisfies all rules.
# program.py
# Each [op, a, b] refers to two distinct performers.
# 1 means a must appear earlier than b, with any gap.
# 2 means a and b must appear next to each other, either order.
# 3 means a and b must NOT appear next to each other.
first_id = opening(count, restrictions)
n is an integer from 2 to 6. There are up to 12 integer triples, possibly repeated or contradictory."""),
    task("digits", "arithmetic", "period(numerator, denominator, base)", """The fraction display counts the nonrepeating prefix as part of the cycle. Return the length of the shortest repeating block in the fractional digits of numerator / denominator written in base, ignoring the integer part and any nonrepeating prefix. Use the terminating representation when possible and return integer 0 for every terminating expansion, including integers.
# fraction_view.py
repeat_width = period(top, bottom, radix)
Inputs are integers with numerator from -120 to 120, denominator from 1 to 80 and base from 2 to 12."""),
    task("contest", "state", "champion(entries)", """Return the integer team ID at the top of the final standings, or 0 if nobody solved a problem. entries has up to 24 integer rows [minute, team, problem, accepted] in arbitrary order. Minute is 0 to 90, team 1 to 5, problem 1 to 4, accepted 0 or 1.
# standings.py
# Process chronologically with input order breaking ties. Each team's first
# acceptance per problem earns one solve and a penalty of the acceptance
# minute plus 20 per earlier rejection for that same team and problem.
# Ignore later attempts on it. Unsolved problems add no penalty.
# Rank by most solves, then least total penalty, then lowest team ID.
award(champion(submissions))"""),
    task("tickets", "optimization", "fare(days, passes)", """Return the lowest total integer price covering every travel day. A pass [span, price, uses] can be bought starting on any travel day and covers that day plus the following span - 1 calendar days. Each row is a separate offer that can be bought at most uses times. Passes may overlap. Every listed day needs coverage only once, even if repeated. Empty travel costs 0. Return -1 if impossible.
# booking.py
quote = fare(itinerary, offers)
days has at most 9 unordered integers from 1 to 20. passes contains at most 4 integer triples with span 1 to 7, price 1 to 20 and uses 0 to 2."""),
    task("weave", "constraints", "mixes(left, right, output)", """Count ways to produce an exact recording by consuming both input tracks fully. At each step take the next note from either track, preserving order within each. Never take three consecutive notes from the same track. output contains required notes with 0 matching any single note. Different sequences of track choices count separately even if notes are identical. Return the integer count, 0 for impossible recordings and 1 for three empty lists.
# mixer.py
routes = mixes(channel_a, channel_b, target)
left and right each have up to 6 integer notes from 1 to 3. output has 0 to 12 integers from 0 to 3."""),
    task("climate", "arithmetic", "mean_temp(samples, start, end)", """Return the time-weighted mean temperature over the interval from start to end, rounded DOWN toward negative infinity to a whole degree. The temperature varies linearly between consecutive samples. Before the first sample and after the last, hold the nearest endpoint temperature constant. Use exact values until the final rounding. Return integer -99 for no samples.
# forecast.py
degrees = mean_temp(history, begin, stop)
samples contains 0 to 9 integer pairs [time, temperature] with strictly increasing times in 0 to 30 and temperatures in -20 to 40. start and end are integer times with 0 <= start < end <= 30."""),
    task("decks", "state", "top_card(cards, moves)", """A card trick sometimes loses track of the top card. Return its final integer value or -1 if no cards remain. The list starts with the top card first. There are 0 to 12 cards with integer values 0 to 9, possibly repeated. Replay up to 16 integer moves from -12 to 12 in order.
# table.py
# Positive k moves the top k cards as a block to the bottom in reverse order.
# Negative -k moves the bottom k cards to the top in their original order.
# In either case use the whole deck if k exceeds the current size.
# Zero discards the top card. Ignore all moves on an empty deck.
reveal(top_card(deck, instructions))"""),
    task("keypad", "optimization", "travel(keys, switch)", """Return the minimum total integer cost to type keys in order. Two fingers start on positions 0 and 9 of a straight row labeled 0 through 9. For each keystroke choose exactly one finger to move to that key and press it. The other stays put. The left finger must stay strictly left of the right finger at all times. Moving costs the absolute difference in positions. Add switch whenever the pressing finger differs from the previous one, even if neither moved. A press at the current position is allowed and counts as a press. No switch cost on the first press. Empty input costs 0.
# trainer.py
effort = travel(sequence, handoff)
keys has at most 11 integers from 0 to 9. switch is an integer from 0 to 8."""),
    task("claims", "constraints", "certain(n, claims, count)", """A logic game gives each player a hidden red or blue badge. Return how many players must be red in EVERY valid assignment. Return integer -1 if none is valid. There are n players numbered 1 to n and exactly count are red. Both are integers with 1 <= n <= 9 and 0 <= count <= n. claims has at most 16 integer triples [speaker, subject, color] with valid player IDs.
# clues.py
# Each claim says the subject is red (color 1) or blue (color 0).
# Every claim made by a red player must be true. Every claim made by
# a blue player must be false. Players can be silent or speak about themselves.
forced = certain(players, statements, red_count)"""),
    task("bells", "arithmetic", "next_chime(clocks, quiet, now)", """Find the first integer minute at or after now and no later than minute 120 when at least two clocks chime outside all quiet intervals. Return -1 if there is no such minute. Each clock is [first, interval] and chimes at first and every interval minutes thereafter. Identical rows represent distinct clocks. Each [start, end] in quiet excludes start through end - 1 only. Intervals may overlap and appear in any order.
# hall.py
minute = next_chime(timers, blackouts, current)
All values are integers. There are 0 to 8 clocks with first 0 to 100 and interval 1 to 16. There are 0 to 6 quiet intervals with 0 <= start <= end <= 121. now ranges from 0 to 120."""),
]
