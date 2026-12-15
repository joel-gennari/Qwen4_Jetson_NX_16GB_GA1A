"""New synthetic cases for the evaluator. No answers travel with the inference jobs."""
CASES = (
    dict(id='glaze', turns=(
        "I'm taping a little strip to the shelf in our ceramics room. Each board on the rack has a "
        "stamp. We used to keep only designs that showed up exactly once. That made sense for the "
        "exhibition, but this is a stock check. A board with no final inspection doesn't count at all.",
        "The spreadsheet is in rack order. Most of the painted ones need to go back in the kiln. "
        "Ignore their colour. The only rows in scope have the result pass. I think we can go alphabetically.",
        "Actually walk the rack from top to bottom as printed. Print a stamp when you reach its first "
        "passing board, then skip later passes with that stamp. Return just the stamps with slashes "
        "between and no spaces."),
        fixed='stamp result\nJ hold\nM pass\nF hold\nJ pass\nR pass\nM pass\nF pass\nJ pass',
        expected='M/J/R/F'),
    dict(id='rail', turns=(
        "For the little model railway I need just the pieces for the outside track. The mockup has "
        "a rectangular grid of 14 by 9 positions. We had a bigger layout at the autumn show and that "
        "one had the track stuck round a wooden base with a lip.",
        "This layout has to fit the donated box. Both outside rows and both outside columns of the "
        "grid itself are track positions. Each corner takes a single piece. The rest is scenery.",
        "Before you give me the order size, the club already has both corners at the left end. We "
        "have no other pieces. How many more pieces do we buy? Output digits only."),
        fixed='', expected='40'),
    dict(id='quota', turns=(
        "There are a few different copies of the little Python export function around. We're staying "
        "with the version below. It was written when an empty box meant no limit. People used to type "
        "minus one in the old form and that made the tests very confusing.",
        "My earlier suggestion to treat zero as missing was wrong. Only None means missing. Pass "
        "through zero, negative numbers and every other supplied value unchanged, even if the fallback is None.",
        "Replace only the return line. Use the form return A if B is None else C with the argument "
        "names in place of A, B and C. Reply with the unindented line only, no fences."),
        fixed='def limit(value, default):\n    return value or default',
        expected='return default if value is None else value'),
    dict(id='ledger', turns=(
        "The archivist has one narrow column for labels and wants a list from the garden records. "
        "I started taking the surnames of all the speakers and sorting them by date. There's room "
        "for initials if that helps, though she asked me not to add anything to the names.",
        "I've now read the actual brief. Forget surnames and initials. The type S marks speakers. "
        "Use only the printed given name, the first column, of each speaker in reverse page order. "
        "We're not using the dates. Don't remove repeated names.",
        "Please give me just that line. A space on each side of a single dash between names."),
        fixed='given family type\nMara Knox S\nTom Yu D\nMara Bell S\nRae Fox S\nLiam Joy D',
        expected='Rae - Mara - Mara'),
    dict(id='relay', turns=(
        "I have to nominate a relay team. Earlier we picked the quickest recorded run regardless "
        "of weather. The new league only recognises a team with at least two dry runs. A wet run "
        "is never part of its time, even if it's a record.",
        "We'll rank them on the slower of their two best dry runs. A smaller time wins. If that "
        "number ties, take whichever has the faster best dry run. The school names look like colours "
        "but they're just the team names. I almost went with the closest school instead.",
        "The times are all seconds. Return only the winning team's name exactly as printed."),
        fixed='team dry wet\nBlue 21,25,30 16\nPink 20,25,42 15\nLime 18 13\nGrey 19,26 12',
        expected='Pink'),
    dict(id='edition', turns=(
        "We need to correct a line in the old theatre programme. The copy editor originally wanted "
        "every Spring to become Summer. She thought the first word was a season, but it's part of the "
        "title. Keep it as it is. The heading and the punctuation have all been approved.",
        "There are three standalone occurrences, and then there's the hall name. We're reprinting "
        "this for two performances, but I only need the change for the matinee. Replace the second "
        "standalone Spring with Autumn. Leave the other two and the hall name untouched.",
        "The designer hates when I put quotes around copy. Return just the corrected line and preserve "
        "the double space after the dash."),
        fixed='Spring —  Spring / Spring at Springfield.',
        expected='Spring —  Autumn / Spring at Springfield.'),
)
