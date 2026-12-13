"""Fresh synthetic issue descriptions. No examples, tests or implementation hints."""

RAW = {
    'overtime': (
        "payroll's high again. xs has daily hours, negatives are corrections. i said look at "
        "each day but actually group days in chunks of k from the start, no overlaps. only "
        "hours above 40 per chunk count. need the total overtime, even that last short week counts."
    ),
    'returns_due': (
        "warehouse says too many refunds. xs is the scan log, positive is a sale and the minus "
        "of that id is a return. how many DIFFERENT sold ids had a return later in the next k "
        "scans incl the kth? any sale can qualify. zero scans take up space too but aren't items."
    ),
    'promo': (
        "basket discount amount pls. xs prices, skip anything zero or less. every group of k "
        "eligible items gets its cheapest item free. keep checkout order, no overlapping groups, "
        "leftover items get nothing. i want the savings, not the bill."
    ),
    'queue_peak': (
        "xs are changes in queue size, starting empty. let it go negative here (data cleanup "
        "later). need the last day it hit the highest end-of-day value, but only looking at the "
        "first k days or all if shorter. first day's day 1. no days? give me 0."
    ),
    'restart': (
        "can we get the number of restarts? readings xs, positive means online. a restart's "
        "the first online sample after at least k straight offline samples (zero is offline "
        "too). don't count the initial start at index 0. previous online history isn't required."
    ),
    'payout': (
        "sales comp changed again. xs is deals, use the k biggest positive amounts or all "
        "positives if short. ties at the cutoff? take just enough to fill the spots, repeated "
        "deals count. deduct the size of every negative deal from that total. payout can't go below 0."
    ),
    'seating': (
        "for seating, xs has group sizes in line. ignore the no-shows (anything <= 0). "
        "we can take up to k people total, in order. stop at the first group that won't fit, "
        "can't split or skip them. just tell me how many people get seats."
    ),
    'alerts': (
        "need a count for chart flags. xs holds temp readings. flag a day when it's strictly "
        "above the average of the k days BEFORE it. must have full history. oh and only flag "
        "if today's reading is positive, even if the average was below zero."
    ),
    'bins_used': (
        "shipping's counting crates wrong. positive numbers in xs are quantities of separate "
        "orders, skip the rest. same quantity means it's a repeat order so pack it just once. "
        "one crate fits k units. no sharing crates across orders. how many crates in total?"
    ),
    'spread': (
        "xs are test scores, even negatives count here. best spread we can get by dropping "
        "exactly k scores? want smallest possible max minus min of what's left. can drop any "
        "positions, repeats are separate. if k is at least the class size return 0."
    ),
    'campaign': (
        "marketing wants the earliest profitable stretch. xs has daily net profit. need the "
        "first k consecutive days whose total is strictly positive and which include a loss "
        "day (zero isn't a loss). return the starting index from 0, or -1 if no match."
    ),
    'visit_gap': (
        "xs is visitor ids, even zero and negatives are real. need how many visits were a "
        "comeback after a break, not how many people. must have visited before and had at "
        "least k other visits in between this visit and their most recent one."
    ),
}
