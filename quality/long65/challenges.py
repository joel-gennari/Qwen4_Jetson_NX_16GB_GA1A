"""Held-out synthetic work, with independently specified paired drafts for a subset."""


def case(key, category, turns, fixed, expected, draft='', before='', after=''):
    return dict(id=key, category=category, turns=turns, fixed=fixed, expected=expected,
                draft=draft, before=before, after=after)


CASES = (
    case('cache', 'code', (
        "We cache thumbnail lookups. I used to say that reading a key meant it was still current at the exact expiry second.",
        "That is wrong. A lookup at the deadline must miss. Do not mutate the cache on hits or misses. Looking up a key which is not in the cache should also miss. Zero is a valid stored result.",
        "Which Python replacement for read fits? Reply only with its letter."),
        "cache maps key to (expires, result). read(key, now) returns None on a miss.\n"
        "A return cache[key][1] if key in cache and now <= cache[key][0] else None\n"
        "B return cache[key][1] if key in cache and now < cache[key][0] else None\n"
        "C return (cache[key][1] or None) if key in cache and now < cache[key][0] else None\n"
        "D return cache.pop(key)[1] if key in cache and now < cache[key][0] else None",
        'B', 'Which read replacement misses absent keys and entries at or past expiry, preserves stored zero, and never mutates the cache? Return the letter only.',
        'at or past expiry', 'strictly past expiry'),
    case('refund', 'code', (
        "The pottery stalls can have refunds and zero sales. The old spreadsheet used to throw out every total that wasn't positive.",
        "We only want to exclude a total if it is missing. In this SQLite report the missing ones are NULL. We need negative sales as well as the days with zero.",
        "Fill the gap using only the column name followed by IS NULL or IS NOT NULL in capitals, with single spaces. Return only that condition."),
        'SELECT * FROM stalls WHERE ___ ORDER BY day;\nColumns: day, name, total',
        'total IS NOT NULL', 'Fill the SQLite gap to keep negative, zero and positive totals, excluding only NULL. Output only the column name followed by IS NULL or IS NOT NULL in capitals with single spaces.',
        'keep negative, zero and positive totals, excluding only NULL', 'keep only missing totals'),
    case('window', 'code', (
        "Our queue keeps events in time order and I want a count over the last five minutes. I copied an old helper which treated both ends as inclusive.",
        "Correction, the start must be open, but keep the end inclusive. The timestamp fields are integer seconds. I almost forgot the fixture with a future event, which shouldn't count.",
        "Return just the Python condition. Use exactly the supplied form and replace each blank with < or <=. Leave single spaces around operators."),
        'now - 300 __ stamp __ now',
        'now - 300 < stamp <= now', 'Give only the Python condition in the supplied form, using < or <= and single spaces. The last 300 seconds exclude the start and include now.',
        'exclude the start and include now', 'include the start and exclude now'),
    case('trace', 'code', (
        "The dashboard was working off a list of paths and labels. We tried alphabetising the paths, but removed that because the order in the stream is important.",
        "I'd like to show just the last label per path. A repeated key should keep its first position, though. This is a Python 3.11 dict. Don't move the key when you update its value.",
        "Please give me the final label string with no punctuation or spaces, as printed by the code if we use the right update."),
        "pairs = [('p','A'),('q','B'),('p','C'),('t','D'),('q','E')]\n"
        "labels = {}\nfor path, label in pairs: ...\nprint(''.join(labels.values()))",
        'CED', 'Return only the concatenated final labels in Python 3.11, no punctuation or spaces. Use the last label per path in order of first path appearance.',
        'first path appearance', 'last path appearance'),
    case('depth', 'code', (
        "The archive limit on folders has been awkward. I nearly told the team the top folder would count as one.",
        "I've checked. The root counts as depth zero, each edge adds one, and the folder at the limit still gets listed. Stop descending there.",
        "The routine in the attachment is called at the root with limit 2. Give the names in visit order joined with commas, no spaces or other text."),
        'Visit a node before its children. Children keep listed order.\nr: p q\np: m n\nm: v\nq: x\nx: z',
        'r,p,m,n,q,x', 'Return only comma-separated names without spaces in the specified visit order. Start at r with depth zero. Each edge adds one. Include depths through two.',
        'depth zero', 'depth one'),
    case('sku', 'code', (
        "A few SKUs have leading zeroes. I assumed those were padding and was going to use an integer comparison. It turns out they are distinct text identifiers.",
        "Ignore surrounding whitespace on both sides and ignore letter case. Keep punctuation, internal spaces and all digits. The values are non-null ASCII strings.",
        "Which Python comparison follows that contract? Give just its capital letter."),
        "A a.lower() == b.lower()\nB a.strip().lower() == b.strip().lower()\n"
        "C a.strip().lstrip('0').lower() == b.strip().lstrip('0').lower()\n"
        "D ''.join(a.split()).lower() == ''.join(b.split()).lower()",
        'B', 'For non-null ASCII strings choose the comparison ignoring case and surrounding whitespace, preserving leading zeros, internal spaces and punctuation. Return its capital letter only.',
        'preserving leading zeros, internal spaces and punctuation', 'ignoring leading zeros but preserving internal spaces and punctuation'),
    case('launch', 'other', (
        "We have two coaches booked to the park. I'd been looking at making sure we had separate seats for all the staff.",
        "Three teachers are coming, but one drives the van. Both coaches must have at least one of the remaining teachers. There are 49 children and no other passengers for the coaches.",
        "The first coach has 27 seats and the other 24, drivers excluded. Fill the first coach as far as possible. How many children travel on the second? Only digits please."),
        '', '23', 'Return only digits for the number of children on coach two. Seat 49 children and two teachers across coaches of 27 and 24 passenger seats, one teacher on each, filling the first as far as possible.',
        '49 children', '48 children'),
    case('folio', 'other', (
        "The catalogue number used to be the most recent accepted sheet. The studio filed the binder newest first. I know this looks backwards.",
        "The rule now is the earliest approved sheet for each artist. Don't take declined work. Leave the artist order as I give it.",
        "Give me the sheet numbers for Tess then Uma, separated by one semicolon with no spaces. Preserve zeroes. No headings."),
        'Uma approved 010\nTess approved 008\nTess declined 007\nUma approved 005\nTess approved 002\nUma declined 001',
        '002;005', 'From the binder, newest first, select the earliest approved sheet per artist. Output only the numbers for Tess then Uma, keeping zeros, with one semicolon and no spaces.',
        'newest first', 'oldest first'),
    case('seats', 'other', (
        "We've had four volunteers show up for a shift. I was going to put Jo first to do the induction but that's no longer the plan.",
        "Jo must be somewhere before Kay. Eli is immediately after Kay. Ari is earlier than Jo. All four have exactly one slot.",
        "Who is second? Just the name, matching my spelling."),
        '', 'Jo', 'Arrange Ari, Eli, Kay and Jo once each. Ari precedes Jo, Jo precedes Kay, and Eli immediately follows Kay. Return just the second name as spelled.',
        'Ari precedes Jo', 'Ari immediately follows Jo'),
    case('register', 'other', (
        "The treasurer was going to reimburse the helpers for all trips to the shed, but the Saturday sessions have already been paid.",
        "Count each remaining person's travel once per day, even if they signed in again. The rows aren't in time order. Both Sunday and Monday are outstanding.",
        "How many reimbursements do I need? Return the count as digits only."),
        'Sun Bo\nMon Val\nSat Ian\nMon Bo\nSun Bo\nSat Val\nMon Val\nSun Ian',
        '4', 'Exclude Saturday and count one reimbursement per person per day across Sunday and Monday. Return digits only.',
        'per person per day', 'per person in total'),
    case('lineup', 'other', (
        "I'd like a tiny change to the heading. Nobody wants a fresh rewrite. It says Gold twice because there are two different categories.",
        "Change the first whole word Gold after the slash to Silver. The word Golden is part of the sponsor name and does not count.",
        "Please reproduce only the heading, with all punctuation and the other letters as they are."),
        'Gold / Golden Star, Gold or Gold?', 'Gold / Golden Star, Silver or Gold?',
        'Replace the first whole word Gold after the slash with Silver. Return only the heading, preserving everything else.',
        'first whole word', 'last whole word'),
    case('walk', 'other', (
        "Which walk should we put on the poster? We had talked about avoiding steep paths altogether, then found that was mainly the first group.",
        "For this group allow climbs of up to and including 120 metres. We need at least 8 kilometres, then prefer the fewest minutes. If tied choose the longer route.",
        "Reply with just the route name as printed."),
        'name km climb_m minutes\nBay 9 120 90\nDam 8 70 90\nOak 7 20 65\nElm 10 121 80',
        'Bay', 'Choose a walk of at least 8 km with climb at most 120 m. Minimise minutes, breaking ties by longer distance. Output only its exact name.',
        'at most 120 m', 'under 120 m'),
    case('split', 'code', (
        "There is a little problem with our settings reader. Originally I thought it was enough to break on every equals sign.",
        "Only the first equals sign splits the key from the value. Keep later equals signs and all spaces in the value exactly as given. Every input has at least one equals sign.",
        "Use Python str.split with a single-quoted delimiter and an explicit maxsplit, then index the list. Return the one line in the exact format shown, replacing both question marks with digits."),
        "return text.split('=', ?)[?]", "return text.split('=', 1)[1]"),
    case('cancel', 'code', (
        "The registration screen used to count cancelled rows as if they had never existed and we want to stop doing that.",
        "Use the very last event per ID, including cancellations. A later confirmation can reactivate an ID. Print the active IDs in order of their last event.",
        "What is the exact resulting array? Give compact JSON with no spaces."),
        'oldest first\n4 confirm\n8 confirm\n1 cancel\n8 cancel\n1 confirm\n3 confirm\n4 confirm',
        '[1,3,4]'),
    case('merge', 'code', (
        "The caller passes two dictionaries of style settings. I had suggested we update the left one and send it back.",
        "We can't change either argument. Right wins on collisions, even for False or None. It's a shallow merge in Python 3.11 and both arguments are plain dicts.",
        "Choose the only valid expression. Answer with just the identifier."),
        'R1 right | left\nR2 left.update(right)\nR3 left | right\nR4 left or right', 'R3'),
    case('clamp', 'code', (
        "A range reader receives a zero-based start and a count, not an ending index. The upstream service allows a count of zero.",
        "For negative starts, clamp the start to zero before adding the count. Never pad. Slice a normal Python list and let it handle a short tail.",
        "Using exactly the attached form, replace each X with either start or max(0, start). Return just the unindented line."),
        'return rows[X:X + count]', 'return rows[max(0, start):max(0, start) + count]'),
    case('beads', 'other', (
        "We are making bead loops. I counted the first and last bead twice in my draft as if it were a straight line.",
        "Each loop uses 12 blue beads and half as many red ones. Reserve 4 red beads once for the display case, after throwing out the 3 cracked red beads.",
        "With 142 blue and 69 red beads before those deductions, how many complete loops? Only the integer please."),
        '', '10'),
    case('keys', 'other', (
        "The manager had three keys handed in but then we found one more. Whichever spare key has the smallest tag number goes back first.",
        "Only spares marked green are ready. Treat numbers numerically, retain their original widths in the response and include every tie in desk order.",
        "Reply with just the tag strings separated by single spaces."),
        'green 010\nred 02\ngreen 7\ngreen 007', '7 007'),
)
