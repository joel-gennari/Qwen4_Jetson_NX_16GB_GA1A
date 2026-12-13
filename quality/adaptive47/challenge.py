"""Six further synthetic requests, separate from the primary comparison."""
from quality.decomp45.tasks import task


TASKS = [
    task("pressroom", "optimization", "portfolios(jobs, wash, rest)", """Count distinct job subsets attaining the maximum possible total reward. A press can run any subset in any order, one uninterrupted job at a time. Job indices are distinct even for identical rows. Count each winning subset once regardless of order, timing or use of the waiver. Include the empty subset, worth zero, if optimal.
# printshop.py
# [release, deadline, duration, ink, reward]. Start at an integer minute >=
# release and finish by deadline inclusive. The press is ready at minute 0.
# Between consecutive jobs with DIFFERENT inks leave at least wash minutes
# from finish to next start. Once at most, waive one such wash entirely.
# Between any two jobs of the SAME ink leave at least rest minutes from
# earlier finish to later start, even with intervening jobs. Never waive rest.
# Idle time counts toward all gaps. No wash before the first or after the last.
choices = portfolios(orders, cleaning, drying)
Return an integer. Up to 5 jobs. All values are integers. 0 <= release < deadline <= 18, duration 1 to 6, ink 1 to 3, reward -2 to 8, wash and rest 0 to 5."""),
    task("vouchers", "state", "shortfall(events)", """Return the total number of unpaid units over all purchases, as an integer. Replay up to 24 integer rows [minute, op, x, y] from an empty wallet with no checkpoints. Minutes are 0 to 30, nondecreasing, with ties in input order.
# wallet.py
# 1 grants x units expiring at minute + y. Expire before any event at
# that minute. 2 purchases x units, spending as much as possible in order
# of earliest expiration. Break ties by earlier grant. Count any unpaid
# units permanently, even across restores. No debt carries forward.
# 3 saves a snapshot of the current wallet under name x, replacing any
# previous snapshot of that name. 4 restores that wallet, discarding the
# current one. Keep original expiration times and drop already expired
# units. Discard snapshots SAVED AFTER the restored one, even at the same
# minute. Keep the restored snapshot unchanged for reuse. Ignore missing
# restores. Restoring never revives an overwritten snapshot.
unpaid = shortfall(log)
For ops 1 and 2, x is 1 to 8. For ops 3 and 4, x is a name from 1 to 4. y is 1 to 10 for op 1 and 0 otherwise. Return 0 if nothing went unpaid."""),
    task("enamel", "constraints", "finishes(ring, steps)", """How many distinct final designs achieve the highest total score? The list gives bead colors in clockwise order on a ring. Perform exactly steps fusions. At each fusion choose any bead of color a and its clockwise successor of color b, including across the list seam. Replace the two adjacent beads by a single bead of color (2*a + b) modulo 5 in their place. Preserve the clockwise order of all other beads. The fusion adds a - b points using the old colors. Start at zero. Even a negative best total counts.
# catalog.py
# Only final colors matter for design identity. Circular rotations are
# identical. A reflection is separate unless also obtainable by rotation.
# Count a design once if ANY history attaining the global maximum ends there.
variety = finishes(colors, rounds)
Return an integer. The ring has 1 to 7 integer colors from 0 to 4. steps is an integer from 0 to len(ring) - 1. Zero steps gives one design."""),
    task("probes", "constraints", "diagnosis(patterns, costs)", """Return the minimum worst-case total cost of identifying a hidden row index with certainty, or integer -1 if impossible. Each row gives the true binary readings of the same probes. Rows with identical values still have separate indices.
# calibration.py
# Pick one probe at a time and observe its reported bit before choosing
# the next probe. Each probe may be used at most once on a run. Pay its
# cost whenever used. On any run at most ONE reported bit may be flipped
# from its true value, anywhere, with no indication whether or when.
# Stop once exactly one row index is consistent with all reports so far
# under that rule. The hidden row is fixed for the run. Guarantee success
# for every row and allowed report sequence. Minimize the maximum cost
# of a run, allowing the choice of probe to depend on past reports.
budget = diagnosis(reference, fees)
patterns has 1 to 5 rows of len(costs) integers, each 0 or 1. costs contains 1 to 6 integers from 1 to 9. One row requires no probes and costs 0."""),
    task("draws", "arithmetic", "posterior(red, blue, reports)", """Return the conditional probability that the initial bag was A given the entire report sequence, in parts per million. Multiply the exact probability by 1000000 and round down to an integer only at the end. Return -1 if the evidence has probability zero.
# draw_log.py
# red and blue each list initial ball counts for bags [A, B].
# Start at A or B with equal probability. For each report draw one ball
# uniformly from the current bag. Move that ball into the OTHER bag.
# After red, switch to that other bag for the next draw. After blue,
# stay at the bag just drawn from. Report 1 requires red, 0 requires blue,
# and -1 means the draw occurred but its color is unknown.
# If a required draw faces an empty bag, that history cannot produce
# these reports. Do not retry, switch or renormalize at that step.
ppm = posterior(red_stock, blue_stock, readings)
Counts are integers from 0 to 4. reports contains up to 7 integers from -1 to 1. Empty reports give 500000."""),
    task("turntable", "state", "travelled(arrows, ticks)", """Return the total number of successful one-cell moves across all ticks as an integer. Slots form a circle in list order, with the last followed by the first. Each slot holds at most one cart. A value of 0 means empty, 1 faces the next slot and -1 faces the previous slot.
# conveyor.py
# At each tick all carts propose one step in their current directions.
# If several carts propose the same destination, ALL those proposals
# fail permanently for this tick, even if the destination is occupied.
# A cart cannot move into the slot of a cart that fails to move. Apply
# this rule until no further failures follow. All remaining proposals
# succeed simultaneously, including swaps and longer cycles.
# Successful carts keep direction. Every failed cart stays and reverses
# direction exactly once before the next tick.
moves = travelled(initial_slots, duration)
arrows has 3 to 9 integer slots. ticks is an integer from 0 to 18. Return 0 if there are no moves."""),
]
