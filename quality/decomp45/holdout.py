"""Second bank of project requests. No expected outputs or checks."""
from quality.decomp45.tasks import task


TASKS = [
    task("postbag", "explicit", "delivered(stamps, routes, goal)", """Our parcel tracker allows an extra transfer at a departure time.
# parcels.py
first_minute = delivered(departures, links, depot)
A parcel is at depot 0 at minute 0. It can wait as long as needed. routes[i] = [a,b] is a one-way trip from a to b departing at stamps[i]. Trips are instantaneous. At most one trip may be taken per minute, except that ONCE in the whole journey you may take a second connecting trip at the same minute. Those two trips can be in either input order. Return the earliest arrival minute at goal or -1 if unreachable. Depot numbers (including goal) are integers 0 to 7. There are 0 to 30 trips in arbitrary order, with nonnegative integer stamps."""),
    task("outlet", "context", "online(n, cables, edits)", """Reconnects leave some nodes marked online after they lose power. How many of the n devices are online after all edits? n is 1 to 30. cables and edits are lists of at most 60 integer pairs [device, upstream]. Device IDs are 1 through n. Follow wiring.py even for self-links, cycles, repeated edits and branches sharing an upstream device.
# wiring.py
# Start with every device disconnected. Apply cables in order, then edits in order.
# Each row REPLACES that device's single upstream link.
# -1 unplugs it, 0 connects directly to mains, 1..n connects to another device.
# Online devices draw power from mains through an unbroken chain of links.
display(online(device_count, initial, journal))"""),
    task("orchard", "explicit", "harvest(row, nights)", """The nursery simulation lets newly planted trees spread too soon.
# monitor.py
balance = harvest(beds, elapsed_nights)
row is a line of up to 30 integer beds. Zero means empty, 1 or 2 is a tree of that variety, and -1 is permanent rock. Each night every tree offers its variety to each adjacent empty bed (immediate left and right, no wrapping). Use the start-of-night state for ALL offers. An empty bed with offers of only one variety grows a tree of that variety. If both varieties offer, the bed remains empty and cannot receive offers for the NEXT TWO nights. Then it is eligible again. After offers are resolved, every tree that made at least one offer dies, even if its offer failed. Other trees survive. Return the number of variety 1 trees minus the number of variety 2 trees after exactly nights nights (integer 0 to 25)."""),
    task("dividend", "context", "payout(weights, cents, start, account)", """We occasionally allocate the spare cents to the wrong accounts. Return the final payout in whole cents for the requested account, applying settlement.py. weights contains 1 to 24 nonnegative integers, with positive total. cents is a nonnegative integer. Amounts and weights may exceed 2**53. start and account are valid zero-based indices.
# settlement.py
# Each quota equals total cents times that account's weight divided by total weight.
# Initially give everyone the floor of their quota. Distribute remaining cents,
# one per account, by descending fractional remainder. Break equal remainders
# by visiting accounts from start inclusive, moving forward and wrapping to zero.
post(account, payout(shares, total_cents, next_turn, account))"""),
    task("ledgerbook", "explicit", "closing(events, floor)", """An inner save sometimes prevents a later rollback.
# balances.py
balance = closing(command_stream, lower_bound)
Process up to 40 [op, amount] integer pairs in order. Start with balance 0 and no open transactions. Op 1 begins a nested transaction. Op 2 commits the innermost open transaction into its parent or, if outermost, makes it permanent. Op 3 rolls back the innermost open transaction. Commit or rollback without an open transaction does nothing. Op 4 adds amount to the balance. If this would take the balance strictly below floor, reject that addition and automatically roll back and close ONLY the innermost transaction if any. Subsequent operations still run normally. At the end roll back all still-open transactions. Return the final balance. floor is a nonpositive integer. Ignore amount for ops 1 to 3. No other ops occur."""),
    task("mixdown", "context", "splice(raw, master)", """Our mixer overcharges for short insertions before a swapped pair. Return the least total cost to consume both sequences completely. raw and master are lists of 0 to 20 integer note IDs. The allowed edits are defined by transport.py.
# transport.py
# Walk both lists left to right. Each move consumes only the indicated NEXT notes.
# Drop one raw note for 2 or add one master note for 3.
# Consume one from each for 0 if equal, 4 otherwise.
# Consume TWO from each for 1 if the two raw notes equal the two master notes
# in reverse order. Consumed notes are never available to later moves.
bill(splice(take, target))"""),
    task("stitch", "explicit", "sewn(values, colors)", """The pattern optimiser either crosses threads or misses nested seams.
# cutter.py
best = sewn(values, thread_colors)
There are 0 to 16 positions in a line. Each has an integer value and a color (integer 0 through 3), given by parallel lists. A seam joins two positions of DIFFERENT colors. Each position may belong to at most one seam, and unused positions are allowed. No seams may cross, so pairs (a,c) and (b,d) with a < b < c < d cannot coexist. Nesting and disjoint seams are permitted. A seam (i,j), i < j, scores values[i] * values[j] minus the number of positions strictly between them, including positions used in other seams. Return the maximum total score. Making no seams scores 0."""),
    task("kiln", "context", "last_job(arrivals, jobs)", """A rush job occasionally displaces a running order on the kiln timeline. Use dispatch.py to return the identifier of the last job to finish. The input consists of parallel lists of 0 to 30 entries in arbitrary order. arrivals[i] is an integer release minute >= 0. jobs[i] is [priority, duration] with integer priority and positive integer duration.
# dispatch.py
# One kiln, no interruptions. Start immediately when idle if any jobs have
# arrived, including arrivals at the exact finish time of the previous job.
# Pick greatest effective priority = supplied priority plus one per FULL 5
# minutes waited since arrival. Break ties by shortest duration, then smallest
# original index. The clock starts at zero and can advance across idle gaps.
ticket = last_job(releases, orders)
if ticket:
    notify(customers[ticket - 1])
else:
    idle_notice()"""),
]
