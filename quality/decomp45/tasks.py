"""Public input only. Each request supplies the relevant parts of two synthetic files."""


def task(slug, group, signature, body):
    return dict(id=slug, group=group, name=signature.split("(")[0],
                prompt=f"Repair {slug}.py. Implement only def {signature}:\n{body}")


TASKS = [
    task("beacon", "explicit", "best_arc(readings, budget)", """The dashboard currently misses arcs through midnight.
# display.py
length = best_arc(hourly, repair_credits)
Return the longest contiguous circular arc in a single day that we can light. Use each slot at most once. A negative reading blocks the slot completely. A positive reading is already lit. Repairing a zero costs 2 credits for the first zero in a run within the chosen arc and 1 for each further consecutive zero. Every arc starts a fresh run even if the preceding slot outside it is zero. All slots in the arc must be lit after repairs. Return 0 if no slot qualifies. readings has 0 to 24 integers, budget is a nonnegative integer."""),
    task("crate", "context", "quote(weights, cap)", """Quotes change when small crates move between shipments. Return the minimum total charge for splitting the ordered list of positive integer weights into nonempty contiguous shipments. Each shipment must respect the positive integer cap on total weight. Empty order costs 0. Use the billing policy and failure convention from the caller. At most 14 crates.
# billing.py
def single(batch):
    handling = 3 + max(batch) - min(batch)
    return handling + (2 if len(batch) == 1 else 0)

fee = quote(weights, limit)
if fee == -1:
    send_to_freight()
else:
    charge(fee)
The function must stand alone without calling billing.py."""),
    task("raffle", "explicit", "winner(events, life)", """The raffle sometimes cancels the wrong ticket.
# draw.py
customer_id = winner(ticket_log, ttl)
events contains up to 32 [time, id] pairs in nondecreasing integer time, with ties processed in list order. A positive id buys one ticket. A negative id cancels the oldest still active ticket of the corresponding positive customer, if any. No id is zero. Tickets expire at purchase time + life, before any event at that time. life is a positive integer. Immediately after the last event choose the customer holding the most active tickets, breaking ties by earliest surviving purchase in list order. Return their positive id or 0 if no active tickets."""),
    task("relay", "context", "alarm(samples, high, low)", """The console highlights the wrong sample after a sensor dropout. Return the position of the start of the first sustained alarm. Respect the console's indexing and missing value conventions. samples contains up to 40 unsigned integer readings or -1 for dropout. high and low are integers with high > low >= 0.
# console.py
# An alarm starts at a reading >= high. Establish it with two MORE
# valid readings >= low in a row. Dropouts neither count nor interrupt.
pos = alarm(stream, hi, lo)
if pos:
    highlight(stream[pos - 1])
else:
    show_normal()"""),
    task("tiles", "explicit", "best_pair(values, width)", """Our editor accidentally allows adjacent selections.
# timeline.py
score = best_pair(frame_scores, frames_per_clip)
Choose exactly two contiguous clips of exactly width frames each with at least one unused frame between them. Return the maximum possible sum of their scores minus the absolute difference of their scores. Each clip's score is its sum of frame values. Negative scores count. Return 0 only as a fallback when no legal pair exists. values is a list of up to 30 integers and width is a positive integer."""),
    task("tolls", "context", "charge(trips, limit)", """Our daily toll cap is being applied in the wrong order. Return total cents billed across all days. trips has up to 30 [minute, cents] pairs in nondecreasing time, ties in input order. Both fields and the daily limit are nonnegative integers. Apply the policy from fares.py without relying on external definitions.
# fares.py
DAY = 1440
# First trip each day costs full fare. Later trips LESS than 60 minutes
# after the most recent full-fare trip that day cost half, rounded UP per trip.
# Determine discounts before capping each day's total, even on zero fares.
invoice_total = charge(trips, daily_cap)"""),
    task("ferry", "explicit", "board(queue, capacity, turns)", """The loading report counts rejected cars twice.
# dock.py
loaded_weight = board(waiting_weights, deck_limit, sailing_count)
queue holds up to 18 positive integer car weights in order. Remove overweight cars (weight > capacity) permanently before the first sailing. For each sailing begin with an empty deck. Examine each waiting car once, in order. Board it if it fits in the remaining space, otherwise defer it. For the NEXT sailing rotate the deferred queue by moving its first car to the back once, keeping all other cars in order. Boarded cars never return. Return total weight boarded across all sailings. capacity and turns are integers from 0 to 20."""),
    task("poll", "context", "leader(ballots)", """The leaderboard keeps stale ballots. Return the winning option number using the conventions below. ballots contains at most 32 [voter, option] integer pairs in arrival order. Voters are positive, options nonnegative. Highest vote count wins.
# screen.py
# Last submission replaces a voter's ballot, including repeat votes.
# Submitting option 0 withdraws that voter's ballot.
# Ties favour the option with the EARLIEST still-current submission.
choice = leader(history)
if choice == -1:
    show_empty()
else:
    render(choice)"""),
    task("ribbon", "explicit", "trim_cost(sizes, target)", """The cutter charges for material after removal instead of before.
# workshop.py
expense = trim_cost(piece_sizes, desired_total)
A ribbon consists of a list of up to 14 positive integer piece sizes. In one move remove either end piece, paying the sum of ALL pieces on the ribbon just before that move. Stop when the remaining sum equals target. Return the least possible total paid, or -1 if impossible. target is a nonnegative integer, and an empty ribbon sums to zero."""),
    task("roster", "context", "streak(days, required)", """The planner sometimes joins shifts through a closure. Return the length of the longest contiguous interval that meets the staffing policy. days has up to 28 integers. A negative entry marks a closed day. Otherwise the entry counts available staff. required is a positive integer.
# planner.py
# Exclude closures. In a qualifying interval we can borrow one person
# on each of at most TWO days, but never on consecutive days.
span = streak(headcounts, minimum)
if span == 0:
    hide_banner()
else:
    show_banner(span)
Each day in that interval must reach required staff."""),
    task("mosaic", "explicit", "changes(colors, palette)", """The necklace checker ignores the seam.
# editor.py
repaint_count = changes(beads, color_count)
Return the minimum number of beads to recolor so that no two distinct adjacent beads in this circular list share a color. The first and last are adjacent when at least two beads exist. Each bead may use any integer color from 0 through palette - 1. Return -1 if impossible. colors contains 0 to 12 valid integer colors and palette is an integer from 1 to 4. Empty and single-bead necklaces need no changes."""),
    task("drain", "context", "spilled(events, rate, capacity)", """The level meter loses water during simultaneous readings. Return the cumulative overflow volume. events contains up to 30 [minute, amount] pairs, possibly out of order. Both fields, rate and capacity are nonnegative integers. Use the simulator's conventions.
# simulation.py
# Start empty at minute zero. Drain continuously at rate units per
# minute whenever nonempty. Add all arrivals at a timestamp together.
# Spill only excess over capacity, retaining a full tank after a spill.
lost = spilled(deliveries, drain_per_minute, tank_size)"""),
]
