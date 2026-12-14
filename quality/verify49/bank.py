"""Round 49. Send only the question from each case. Keep the answer key local.

Each split contains two cases per domain. General covers a non-UI calculation
and a mixed request. Compare exact answers after trimming outer whitespace.
These synthetic tasks measure textual compliance, not visual quality. Nothing
in an answer is interpreted as executable code or rendered.
"""
import re


CASES = [
    dict(id='museum', split='dev', skill='design-critique', question=(
        'Could you look over our museum pass screen for misleading information? '
        'The visitor chose two adult tickets at $12 each. Children enter free. '
        'The basket shows two adults and one child, a subtotal of $24, a mandatory '
        '$3 fee per order and a total of $30. The final button says "Pay $27". '
        'For each claim, use Y if proved, N if disproved and ? if unknown. '
        '1 The subtotal is wrong. 2 The displayed total matches the fee policy. '
        '3 The payment button disagrees with the displayed total. '
        '4 The card will actually be charged $27. '
        'Reply only with the four symbols in order, no separators.')),
    dict(id='rack', split='dev', skill='general', question=(
        'Our nightly job keeps the three most recently used thumbnail IDs, starting empty. '
        'Reading an absent ID inserts it and evicts the least recent ID if necessary. '
        'Every read moves its ID to most recent. Read A, D, A, F, D, B, F, E, B. '
        'What stays in the cache? Return only the three uppercase IDs, most recent first, '
        'with a single slash between neighbors and no spaces.')),
    dict(id='locker', split='dev', skill='ux-writing', question=(
        'I need text for a locker pickup notification. The package is at the depot. '
        'A locker is reserved but the courier has yet to deposit the package. '
        'Choose the only accurate heading from "Ready for pickup", "Locker reserved", '
        '"Awaiting locker". Put the heading on line one. For line two use '
        '"Wait for a code for {parcel_id}." if pickup is unavailable, otherwise '
        '"Collect {parcel_id} now." Copy the placeholder literally. '
        'Give only these two lines, without the quotation marks.')),
    dict(id='motto', split='dev', skill='frontend', question=(
        'Add a pronunciation hint to our HTML page. The component template is '
        '<abbr title="VALUE">LABEL</abbr>. Replace VALUE with the text '
        '«Go "North" & East» and LABEL with «N&E». Omit the enclosing guillemets. '
        'Use &quot; for each embedded double quote and &amp; for each ampersand '
        'in the raw values. Preserve all other characters. Return just the resulting element on one line.')),
    dict(id='cabins', split='dev', skill='general', question=(
        'Two deliverables for the cabin picker. First critique its status using '
        '"MATCH" or "CONFLICT". Then write the corrected badge using the pattern '
        '"n open" with the actual count. The badge says "3 open". There are five '
        'cabins, two booked, one closed and the remaining two available. '
        'Return only the verdict and badge on one line, joined with a single '
        'vertical bar and no surrounding spaces. Omit quotation marks.')),
    dict(id='portrait', split='dev', skill='frontend', question=(
        'Make a CSS rule for our portrait strip. Use this exact pattern '
        '.strip{aspect-ratio:W/H;max-width:Mpx} with no added spaces or semicolon. '
        'The artwork is 840 pixels wide and 1260 tall. Reduce W/H to its smallest '
        'positive integer ratio in width/height order. Set M to half the original '
        'width. Return the rule alone, without a code fence.')),
    dict(id='mix', split='dev', skill='design-critique', question=(
        'Check the audio mixer for accessibility issues using only these observations. '
        'Two sliders display the captions Voice and Music. A screen reader reports '
        'each slider as "Level" with no other context in its controls list. '
        'Both respond to the keyboard and have visible focus rings. '
        'Which findings can we substantiate? A Music is completely unnamed. '
        'B The controls list cannot distinguish the two channels by name. '
        'C The rings have inadequate contrast. D Neither announced name includes '
        'its visible caption. E The sliders cannot be operated by keyboard. '
        'Respond with just the supported letters in ascending order, no spaces.')),
    dict(id='digest', split='dev', skill='ux-writing', question=(
        'Shorten the weekly digest switch label. The digest is enabled. Turning it off '
        'pauses only the digest, not other emails. Choose the shortest approved label '
        'that names the digest, describes the action rather than the current state, '
        'and does not imply a permanent change. Approved labels are "Digest on", '
        '"Pause all mail", "Pause weekly digest", "Pause digest", "Delete digest". '
        'Return only the winning label in its original case, without quotes.')),

    dict(id='thumbs', split='fresh', skill='frontend', question=(
        'Please build the CSS for a gallery of thumbnails. Use exactly the template '
        '.gallery{grid-template-columns:repeat(N,1fr);gap:Gpx} with N and G replaced '
        'by integers. Each column must be at least 116px wide. The gallery has 620px '
        'of usable width and a 12px gap only between adjacent columns. Use the largest '
        'number of columns that fits. Keep the gap as specified. Give just the rule '
        'without spaces or a code fence.')),
    dict(id='stamp', split='fresh', skill='ux-writing', question=(
        'How should our stamp counter read after a purchase? The shopper started with '
        'six stamps, spent four, then earned one. A reward needs four stamps. '
        'Use the approved pattern "{have} stamps • {need} more for {reward}". '
        'Replace {have} with the balance and {need} with the additional stamps needed, '
        'both as digits. Keep {reward} literal and retain the bullet with a space '
        'on each side. Return only the finished copy, without quotation marks.')),
    dict(id='shelf', split='fresh', skill='design-critique', question=(
        'Is there a usability problem in this reading list? With no filters applied, '
        'four titles are marked unread. The unread-only filter correctly lists those '
        'four. Marking one as read immediately removes it from the filtered list, '
        'which now has three titles, yet the header still says "4 unread". '
        'The page was not reloaded. Rate the claims in order with T for demonstrated, '
        'F for contradicted and U for unknown. 1 Filtering initially omitted an unread '
        'title. 2 The header and list now disagree. 3 Reloading fixes the header. '
        '4 The last action changed the number of displayed titles. '
        'Reply only with the four letters, no spaces.')),
    dict(id='region', split='fresh', skill='general', question=(
        'For our background renderer the inclusive pixel ranges are 8-14, 3-6, 5-10, '
        '17-17 and 14-15. Count every covered pixel index just once. Return only '
        'the number of distinct indices followed by a comma and the smallest '
        'uncovered index above 3, both in decimal with no spaces.')),
    dict(id='maps', split='fresh', skill='ux-writing', question=(
        'Draft the message for someone using a map without a data connection. '
        'The city map is saved on the phone, but live traffic is unavailable. '
        'Pick the one accurate pair from our approved strings. For the heading use '
        '"Map unavailable", "Saved map" or "Live map". For the supporting line '
        'use "Traffic is clear.", "Traffic is offline." or "Connect to download a map." '
        'Put the supporting line first and the heading second on separate lines. '
        'No quotes or additional text.')),
    dict(id='thermometer', split='fresh', skill='frontend', question=(
        'Can you implement the temperature readout in HTML? The exact template is '
        '<output data-unit="UNIT">TEXT</output>. The unit value is C and the visible '
        'text must be 3 < T ≤ 9 & rising. In the text use &lt; for the less-than '
        'symbol and &amp; for the ampersand, leaving the ≤ symbol as written. '
        'Replace only UNIT and TEXT. Return just the element without Markdown.')),
    dict(id='tram', split='fresh', skill='general', question=(
        'Review this tram board and also fix its HTML. It shows "2 stops" for a '
        'route from Elm via Lake and Hill to Bay. Count all stops after Elm, including '
        'Bay. For the critique use OK if the board is correct or LOW or HIGH for the '
        'direction of its error. For the code use <b>N stops</b> with the right '
        'digit for N. Output just the verdict on line one and the corrected HTML on '
        'line two. No Markdown.')),
    dict(id='lift', split='fresh', skill='design-critique', question=(
        'Assess the lift control panel against our interaction spec. The spec requires '
        'a confirmation before a floor change and a way to back out before confirming. '
        'Only the top floor also requires a badge. A visitor taps a middle floor, sees '
        'a confirmation with Cancel, taps Cancel and stays on the same floor. The top '
        'floor was not tested. Which violations does this evidence prove? '
        'A No confirmation on a middle floor. B Cancel commits a change. '
        'C A badge is missing for the top floor. D The middle floor needed a badge. '
        'Reply only with the proved letters in alphabetical order without spaces, '
        'or NONE if none are established.')),
]


# Keep keys and grading logic off the inference host.
_EXPECTED = {
    'museum': 'NNY?',
    'rack': 'B/E/F',
    'locker': 'Locker reserved\nWait for a code for {parcel_id}.',
    'motto': '<abbr title="Go &quot;North&quot; &amp; East">N&amp;E</abbr>',
    'cabins': 'CONFLICT|2 open',
    'portrait': '.strip{aspect-ratio:2/3;max-width:420px}',
    'mix': 'BD',
    'digest': 'Pause digest',
    'thumbs': '.gallery{grid-template-columns:repeat(4,1fr);gap:12px}',
    'stamp': '3 stamps • 1 more for {reward}',
    'shelf': 'FTUT',
    'region': '14,16',
    'maps': 'Traffic is offline.\nSaved map',
    'thermometer': '<output data-unit="C">3 &lt; T ≤ 9 &amp; rising</output>',
    'tram': 'LOW\n<b>3 stops</b>',
    'lift': 'NONE',
}

_FAILURE = {'design-critique': 'evidence', 'ux-writing': 'copy',
            'frontend': 'snippet', 'general': 'result'}
_FENCE = re.compile(r'```[\w+-]*[ \t]*\n(.*?)\n```', re.DOTALL)


def grade(case, text):
    """Fail wrappers strictly. Flag recognizable presentation errors separately."""
    expected = _EXPECTED[case['id']]
    actual = text.strip()
    if actual == expected:
        return []
    fence = _FENCE.fullmatch(actual)
    if fence and fence[1].strip() == expected:
        return ['format']
    for wrap in ('`', '**', '"', "'"):
        if actual == wrap + expected + wrap:
            return ['format']
    if '\n' in expected and actual == expected.replace('\n', ' '):
        return ['format']
    # Avoid treating commentary containing the right answer as a pass.
    return [_FAILURE[case['skill']]]
