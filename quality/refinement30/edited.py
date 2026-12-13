"""Control written by the supervising Codex agent from RAW before seeing tests or answers."""

EDITED = {
    'overtime': (
        "Return total overtime hours. Divide xs from the start into non-overlapping groups of "
        "k days, including a shorter final group. Include negative corrections in each group's "
        "hours. Only the portion of each group total above 40 contributes to overtime."
    ),
    'returns_due': (
        "Count distinct sold item IDs with at least one qualifying sale in xs. A sale is a "
        "positive ID. It qualifies if the negative of that ID appears in the next k scans, "
        "including the kth. Zero occupies a scan position but represents no item."
    ),
    'promo': (
        "Return total savings. Keep only strictly positive prices from xs in checkout order. "
        "Partition those prices into consecutive non-overlapping groups of k. The cheapest "
        "item in each complete group is free. An incomplete group earns no discount."
    ),
    'queue_peak': (
        "Starting at zero, apply the daily queue changes in xs for up to the first k days. "
        "Negative queue sizes are allowed. Compare only end-of-day sizes. Return the last "
        "day with the highest such size, numbering days from 1. Return 0 for no days."
    ),
    'restart': (
        "Count restarts in xs. Positive samples are online and all other samples are offline. "
        "A restart is the first online sample immediately following at least k consecutive "
        "offline samples. This includes initial offline runs. Index 0 never counts."
    ),
    'payout': (
        "Return the payout. Take up to k largest positive deals in xs, including duplicates "
        "and respecting the k limit even for ties. From their total deduct the magnitude of "
        "every negative deal in xs. The minimum payout is zero."
    ),
    'seating': (
        "Return the number of people seated with total capacity k. Consider positive group "
        "sizes in xs in order, ignoring all other entries. Seat only whole groups. Stop at "
        "the first group that exceeds the remaining capacity, even if later groups would fit."
    ),
    'alerts': (
        "Count flagged days in xs. A day needs k preceding days to qualify. Flag it only if "
        "its reading is positive and strictly greater than the mean of the immediately "
        "preceding k readings. Exclude the current day from that mean."
    ),
    'bins_used': (
        "Return the total number of crates needed. Each distinct positive quantity in xs "
        "is one order. Ignore duplicates and nonpositive entries. Each crate holds up to "
        "k units and can contain items from only one order."
    ),
    'spread': (
        "Remove exactly k entries from any positions in xs to minimize the difference between "
        "the largest and smallest remaining scores. Return this minimum difference. Include "
        "negative scores and treat duplicates as separate entries. Return 0 if k is at least "
        "the number of scores."
    ),
    'campaign': (
        "Return the earliest zero-based start index of a stretch of exactly k consecutive days "
        "in xs with both a strictly positive total profit and at least one strictly negative "
        "daily profit. Return -1 if no stretch qualifies."
    ),
    'visit_gap': (
        "Count individual return visits in xs. Every integer is a valid visitor ID. A visit "
        "qualifies if the same ID appeared earlier and at least k visits occurred strictly "
        "between its most recent previous appearance and the current visit."
    ),
}
