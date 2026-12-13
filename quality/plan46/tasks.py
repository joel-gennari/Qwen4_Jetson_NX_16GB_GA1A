"""Complete public requests. Examples and grading fixtures live separately."""
from quality.decomp45.tasks import task


TASKS = [
    task("gallery", "explicit", "best_show(shows, limit)", """Our calendar recommends incompatible exhibits.
# exhibition.py
income = best_show(proposals, vacancies)
Each proposal is [start, end, theme, income]. The list is unordered. Times are integers with 0 <= start < end, themes are integers 1 to 4, and incomes are signed integers. Schedule at most limit exhibits in chronological order. An exhibit may start exactly when the previous one ends. Consecutive scheduled exhibits must have different themes even if separated by idle time. Return the greatest possible total income. Leaving every slot empty is allowed. There are at most 16 proposals and limit is an integer from 0 through 6."""),
    task("shelf", "context", "misses(actions, seats)", """Our memory display omits failed loads. Return the read miss count after replaying the policy below, starting with an empty shelf. Each action is [op, id] with op 1, 2 or 3 and a positive integer id. There are at most 40 actions and seats is an integer from 1 through 8.
# viewer.py
# 1 reads. Every read of an absent entry counts as a miss. Load it unpinned
# if possible. If full, evict the least recently READ unpinned entry first.
# A full shelf with every entry pinned cannot load anything.
# 2 pins a resident entry, 3 unpins it. Neither changes read recency.
# Pins are boolean. Ignore both operations on absent entries.
display(misses(log, slots))"""),
    task("crossing", "explicit", "fatigue(heights, stride)", """A hiker may use one shortcut.
# trail.py
cost = fatigue(altitudes, pace)
Start on the first rock and finish on the last. A normal jump advances from 1 through stride positions, costing the absolute difference in rock heights. Once at most on the entire route, jump exactly stride + 1 positions for zero cost. No other jumps are allowed. A height of -1 marks a missing rock that cannot be landed on but may be jumped over. Return the minimum total cost, or -1 when unreachable. There are 1 to 36 integer heights, all nonnegative except missing rocks. Both endpoints exist. stride is an integer from 1 to 5."""),
    task("gradient", "context", "steepest(points, gap)", """Our elevation chart highlights the wrong starting point. Return the marker for the steepest allowed slope according to the chart. points contains at most 30 [x, y] integer coordinates in strictly increasing x order. gap is a positive integer. Coordinates may exceed 2**53.
# chart.py
# Consider every earlier/later pair at least gap apart in x.
# Maximize signed rise divided by run, even on a descending trail.
# Compare exactly. Break equal slopes by shorter run, then earlier start.
marker = steepest(profile, spacing)
if marker:
    highlight(profile[marker - 1])
else:
    reset_highlight()"""),
    task("quarry", "explicit", "route_count(grid)", """The route counter allows miners to miss the inspection.
# mapview.py
display(route_count(cells))
Count distinct paths from the top left to the bottom right moving one cell right or down each step. Enter exactly ONE inspection cell, counting the starting and ending cells too. Cells marked 1 are inspections, 0 ordinary, -1 blocked. A blocked cell may never be occupied, even at either endpoint. Return the number of valid paths as an integer. grid is a nonempty rectangular list of lists, 1 to 10 rows and 1 to 10 columns."""),
    task("radio", "context", "audience(n, log)", """How many listener notifications have actually been delivered? Apply the network changes in order. There are n stations numbered 1 to n, initially with no links. log contains at most 50 integer triples [op, a, b]. a and b are distinct station numbers and n is 2 to 15.
# feed.py
# op 1 adds one undirected link between a and b. Parallel links are allowed.
# op 2 removes ONE such link if present, ignoring the order of its endpoints.
# op 3 broadcasts from a (ignore b). Every OTHER station reachable from a
# via currently live links receives exactly one notification per broadcast.
total_notifications = audience(count, actions)"""),
    task("bubbles", "explicit", "burst_rounds(colors, threshold)", """Our playback merges groups too early.
# animate.py
duration = burst_rounds(line, size)
In one round mark ALL maximal consecutive runs of equal colors of length at least threshold in the current line. Remove every marked run simultaneously. Join the remaining pieces in order and repeat until no qualifying runs exist. Return the number of rounds that removed anything, or 0 if the initial line is stable. colors contains up to 50 integer color IDs from 0 to 5. threshold is an integer from 2 through 5."""),
    task("rotor", "context", "dial_cost(targets, size, penalty)", """Our controller pays too many reversals. Return the minimum total cost to visit the targets in order. The dial has size positions labeled 0 through size - 1. size is an integer from 2 to 24. penalty is a nonnegative integer and targets contains up to 30 valid integer positions.
# controller.py
# Begin at zero with no prior movement. Each move goes clockwise or
# counterclockwise straight to the requested position, wrapping as needed.
# Either direction is allowed even if longer, but no extra laps.
# Pay one per position traversed plus penalty each time direction changes.
# An already aligned target costs nothing and preserves the previous direction.
show(dial_cost(sequence, dial_size, backlash))"""),
    task("switchback", "explicit", "zigzags(levels, delta)", """A survey score rewards alternating climbs and descents.
# track.py
score = zigzags(readings, minimum)
Return the length in readings of a longest subsequence whose consecutive differences alternate strictly in sign and each have absolute value at least delta. Readings may be skipped but never reordered. The first difference may have either sign. A single reading is valid and an empty list scores 0. levels has up to 60 signed integers. delta is a positive integer."""),
    task("locker", "context", "last_slot(actions, size)", """The station receipt prints the wrong locker after a collection. Replay up to 50 integer pairs [id, preferred], starting empty, with positive customer ids. size is an integer from 1 through 15. preferred is -1 or an integer from 0 through size - 1.
# receipt.py
# -1 releases the customer's locker if held. A request from an existing
# customer returns the same locker. Otherwise select the first free locker
# starting at preferred and moving forward cyclically. Full means failure.
# Report the result of the LAST request, ignoring later releases.
ticket = last_slot(events, lockers)
if ticket:
    label(locker_names[ticket - 1])
else:
    show_failure_or_no_request()"""),
    task("posters", "explicit", "painted(rects)", """The sign shop double-counts overlapping layers.
# canvas.py
total = painted(panels)
Start with a blank plane. Each rectangle toggles paint on every point inside it. Return the area painted after all toggles, so a point covered an odd number of times counts once. Each rectangle is [left, bottom, right, top] with integer coordinates and left < right, bottom < top. Edge contact adds no area. There are 0 to 15 rectangles. Coordinates can be negative and may have magnitude up to 10**12."""),
    task("studio", "context", "takes(lengths, seconds, rewind)", """Our audition player sometimes overestimates how many takes fit. Return the largest number of complete takes that fit the session policy below. lengths is an ordered list of 0 to 30 positive integer durations. seconds and rewind are nonnegative integers.
# soundcheck.py
# Play consecutive takes from any starting index without wrapping.
# At most one take in the chosen interval may be skipped, at a time cost
# of rewind instead of its length. A skipped take does not count as played.
# Include sessions ending exactly at the time limit.
display(takes(durations, time_limit, seek_cost))"""),
]
