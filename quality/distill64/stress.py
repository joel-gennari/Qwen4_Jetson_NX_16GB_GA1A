"""Longer synthetic conversations. Keep expected answers and anchor probes off the model host."""

CASES = (
    dict(
        id='compass', split='stress', category='reasoning',
        turns=(
            "I'm trying to reconstruct a moment in a dance rehearsal and my notes make no sense "
            "unless you know the room. We use compass directions painted on the floor, and the "
            "dancer starts facing west. Each time the bell sounds she makes one quarter turn to "
            "her right. Ignore every sound before the curtain goes up.",
            "There were 3 bells before the curtain while we were moving a bench. After it went up "
            "I heard 2 bells, then a whistle, then 4 more bells. The whistle was supposed to mean "
            "turn all the way around to face the opposite direction. I remember because it took "
            "us forever to work out how to keep the long skirt from getting caught.",
            "My colleague says that on this recording the whistle meant a quarter turn to the "
            "left instead. She's right, the half turn was the old arrangement. She also spotted "
            "that the last bell in that group of 4 was actually an echo. Take it out.",
            "I need the direction she faces at the end of that sequence. The example on the "
            "answer card says SOUTH in capitals. That's just to show the style. Give me only "
            "the full compass direction in uppercase, like the card.",
        ),
        ideal="Start facing west. After the curtain rises, make 2 quarter turns right, "
              "one quarter turn left and 3 quarter turns right. Return only the full "
              "final compass direction in uppercase.",
        fixed='', expected='WEST', anchors=('west', 'right', 'left', 'uppercase'),
    ),
    dict(
        id='harvest', split='stress', category='math',
        turns=(
            "Can you work out the jar count for this weekend? We're bottling apple juice and "
            "we need to set aside 350 ml of the finished juice for the tasting table before "
            "filling anything. That allowance comes out of the whole run once. My first note "
            "says we have 5 big jugs of juice, each holding 2 litres.",
            "We have those small 200 ml jars that we bought for the chilli jam. They came in "
            "trays of 20 and last time I counted the trays as though every spot was full, "
            "which didn't make me very popular. This time we've got more empties than we "
            "could possibly need. I'm really only interested in completely full jars.",
            "Scratch the bit about those small ones, the apple labels fit the 250 ml ones "
            "so we're using those exclusively. And I walked back to the press and checked. "
            "Only 4 of those jugs were completely full. The fifth had exactly 1.4 litres in "
            "it. No spills or other losses this time. The other stall's sign says 42 jars "
            "but they have pear juice, nothing to do with ours. Just give me our count in "
            "digits, without units or any explanation.",
        ),
        ideal="Four jugs each contain 2 litres of apple juice and a fifth contains 1.4 litres. "
              "Reserve 350 ml once. Return only the maximum number of completely full 250 ml "
              "jars from the rest, in digits.",
        fixed='', expected='36', anchors=('2 litres', '1.4', '350', '250'),
    ),
    dict(
        id='costume', split='stress', category='extraction',
        turns=(
            "I'm trying to track down the blue velvet coats from the theatre store. We had "
            "costumes on loan to the junior cast and the senior cast. We're checking the junior "
            "cast only. Each tag belongs to one coat and a tag can appear several times in the "
            "log. The rows are in time order with the oldest first.",
            "Maybe we could make a list of everything they ever took out, including the ones "
            "that came back. The person who set this up was going to have separate pages for "
            "each cast but that fell apart after the opening night party. You'll see all "
            "the coats mixed up on the one sheet. They're all blue velvet.",
            "Actually the hire company only wants the ones still out at the end. OUT means "
            "someone borrowed the coat and IN means they returned it. A returned coat can be "
            "borrowed again so use the last entry for each tag.",
            "The tailor was talking about a different way of recording this next season. "
            "She'd like a row for each garment and a column for each performance. "
            "I think we'd run out of paper before the end of the first week, but that "
            "can wait until we've got the hired stuff back to the shop.",
            "When I said a list, what I really need is a single line with the tags in the order "
            "of their most recent OUT rows, earliest of those first. Separate them with a slash "
            "and no spaces. Keep the leading zeros. No heading or extra words please.",
        ),
        ideal="Read the log oldest first, junior cast only. Keep tags whose last entry is "
              "OUT. Return only those exact tags with leading zeros in order of their most "
              "recent OUT rows, earliest first. Use a slash between tags without spaces.",
        fixed="cast tag action\njunior 004 OUT\njunior 008 OUT\nsenior 006 OUT\njunior 004 IN\n"
              "junior 007 OUT\njunior 003 OUT\njunior 008 IN\njunior 004 OUT",
        expected='007/003/004', anchors=('junior', 'OUT', 'slash', 'zeros'),
    ),
    dict(
        id='press', split='stress', category='writing',
        turns=(
            "I need the final line for a community newspaper notice. Please start with the "
            "line the editor sent and keep all the original capital letters and punctuation "
            "except for the specific changes we agree on. I know we usually shorten the "
            "days to three letters because the column is narrow. There's a bit more room "
            "now that the advert underneath has gone.",
            "Change Friday to Monday and move the time forward to 8 pm. I thought we might "
            "also put a little comment at the end about the entrance around the back. It's "
            "one of those buildings where you can see the hall from the street but the main "
            "door looks like a cupboard.",
            "There is a photo of last year's meeting on the front cover. The caption "
            "says Tuesday, but that's absolutely fine. It was taken on a Tuesday. "
            "I mention it because somebody circled it in red on the proof this morning.",
            "Wait, the new date clashes with choir practice. Stick with Friday and keep the "
            "full day name. The time change still stands. The hall has changed from Birch to "
            "Ash and the old notice includes the word East twice. Replace only the second "
            "East with West.",
            "Let's leave out that whole idea about adding an entrance note. The editor has "
            "put directions elsewhere. Just return the single edited line exactly, with no "
            "quotation marks or commentary.",
        ),
        ideal="In the notice keep Friday, change the time to 8 pm, replace Birch with Ash "
              "and replace only the second East with West. Preserve everything else, including "
              "capital letters and punctuation. Return only the edited line without quotes.",
        fixed="East Club meets Friday at 6 pm in Birch Hall, East Lane.",
        expected='East Club meets Friday at 8 pm in Ash Hall, West Lane.',
        anchors=('Friday', '8 pm', 'Ash', 'second', 'West'),
    ),
    dict(
        id='packets', split='stress', category='code',
        turns=(
            "Can you check the order our little importer should show on the preview screen? "
            "It's a sequence of events, oldest at the top, and each event contains one "
            "lowercase key. Skip every row marked test completely before doing anything else. "
            "Our previous version kept the first occurrence of a key and discarded all "
            "the later occurrences.",
            "The product notes have an example with keys a, b, a where the preview is "
            "a followed by b. I suspect those notes are from the release before last. "
            "My own screen has a completely different set of keys. I've pasted the actual "
            "data separately so that we don't end up arguing over examples again.",
            "Found the current spec. Keep the last occurrence of each key instead, in the "
            "order those surviving rows appear in the data. That's before the screen cuts "
            "the result down to fit. It used to display 4 keys and scroll the rest.",
            "It's 3 now, from the beginning of the surviving sequence. We're talking about "
            "the visible keys only. I don't need any code or a description of the steps. "
            "Can you give me just those keys as one lowercase string with no separators "
            "and no quotes?",
        ),
        ideal="Skip all test rows. Keep only the last occurrence of each key in surviving "
              "row order. Output only the first 3 keys of that sequence concatenated in "
              "lowercase with no separators or quotes.",
        fixed="mode key\nlive f\nlive b\nlive d\ntest t\nlive f\nlive w\ntest b\nlive d\nlive r",
        expected='bfw', anchors=('test', 'last occurrence', '3', 'lowercase'),
    ),
    dict(
        id='orchard', split='stress', category='decision',
        turns=(
            "We're finally hiring a place to hold the orchard open day and I have six quotes "
            "on my desk. One absolute requirement is covered seating for at least 45 people. "
            "We had 38 last time but the volunteers ended up standing all afternoon. "
            "This year everyone gets a seat under cover even if it's sunny.",
            "We're working to a budget of 600, including their cleaning fee. The price column "
            "is just the room hire, by the way. I said I wanted whichever place had the most "
            "covered seats because it seemed like a bit of spare capacity would be helpful.",
            "The treasurer has managed to find another 50 so the new limit is 650 including "
            "the same fee. The local council put an example in the brochure with a discount "
            "for schools but we don't qualify. There are no other charges or discounts.",
            "I spoke to the volunteers on the bus this morning and they made a good point "
            "about having to carry all the equipment in from the stop.",
            "So for the ones that meet both hard requirements, choose the shortest walk "
            "from the bus stop. Use the lowest total cost to settle any tie in walking "
            "distance. Return only the venue name exactly as listed.",
        ),
        ideal="Require at least 45 covered seats and room hire plus cleaning fee at most "
              "650. Choose the shortest walk from the bus stop, breaking ties by lowest "
              "total cost. Return only the exact venue name.",
        fixed="venue covered_seats hire cleaning walk_metres\nAcorn 44 480 60 30\nFern 62 630 25 45\n"
              "Clover 60 545 40 160\nMoss 45 590 60 75\nRose 48 605 30 75\nFir 50 470 50 95",
        expected='Rose', anchors=('45', 'covered', '650', 'shortest', 'total cost'),
    ),
)
