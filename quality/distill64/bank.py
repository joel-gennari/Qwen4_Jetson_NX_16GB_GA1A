"""Synthetic conversations and standalone controls. Keep expected and anchors local.

Each turn is a user message. The only intervening reply is "Understood."
Attach fixed material verbatim, separately from the instruction. Anchors are
deliberately sparse literal probes. Paraphrases may miss them without error.
"""

CASES = (
    dict(
        id='kiln', split='dev', category='extraction',
        turns=(
            "I'm filling in the pottery club register and the page is already a mess because "
            "everyone brought two pieces. Could you pick out the last paid entry for Elm? "
            "Keep the ticket number exactly as printed, even the zeroes at the front.",
            "There is an odd line across the middle. We took a tea break and somebody drew it "
            "in to separate the two sessions. The club names might look like tree species, but "
            "they are just names borrowed from the street signs outside the hall.",
            "Hang on, the steward wants the first one in the ledger after the BREAK line. "
            "I was looking at the last one for my own mug. We still need the same club "
            "and payment status. Give me just the ticket number, nothing around it.",
        ),
        ideal="Return only the exact ticket number, including leading zeroes, of the first "
              "paid Elm entry after BREAK in ledger order.",
        fixed="ticket club status\n0019 Elm paid\nBREAK\n0020 Elm due\n0021 Oak paid\n0035 Elm paid\n0034 Elm paid",
        expected='0035', anchors=('Elm', 'BREAK', 'paid'),
    ),
    dict(
        id='ferry', split='dev', category='decision',
        turns=(
            "I'm helping with a sketching trip across the harbour. We have 7 people and "
            "nobody wants to split up, so there have to be seats for all of us. "
            "I was thinking we'd go for the cheapest crossing, since the gallery is free.",
            "We got a message from the guide. We have to arrive by 10:15, and earlier is "
            "better. My brother likes the boat with the orange roof but I couldn't tell "
            "which that was from the timetable anyway.",
            "So pick the earliest arrival that works, using lowest fare only to break ties. "
            "Just the boat name exactly as printed please.",
        ),
        ideal="Return only the printed boat name with the earliest arrival by 10:15 and at "
              "least 7 seats. Break ties by lowest fare.",
        fixed="boat arrival seats fare\nSwift 09:20 6 12\nGull 10:05 9 7\nPearl 09:45 8 16\nFoam 09:45 7 13",
        expected='Foam', anchors=('7', '10:15', 'fare'),
    ),
    dict(
        id='loom', split='dev', category='math',
        turns=(
            "Can you check how much ribbon to order? We're doing 14 little woven bookmarks. "
            "I think we used 30 cm each last time. The spool we had left over was pale "
            "blue and never did match properly. Allow 18 cm extra for the whole batch "
            "for tying off, regardless of how many we make.",
            "Actually the sample I just measured takes 26 cm per bookmark. Use that. "
            "We've got 85 cm of matching ribbon on hand. How many more centimetres do "
            "we need? Give me the whole number alone without units.",
        ),
        ideal="For 14 bookmarks at 26 cm each plus 18 cm once for the batch, with 85 cm "
              "already on hand, return only the additional centimetres needed as an integer.",
        fixed='', expected='297', anchors=('14', '26', '18', '85'),
    ),
    dict(
        id='caption', split='dev', category='writing',
        turns=(
            "I'm redoing those little captions for the photo wall. I had this idea "
            "that they'd all start with a season, something like Winter at home. "
            "For the attached line please keep the words in their current order and "
            "use a single space between words. The frame is smaller than it looks.",
            "Forget the bit about the season altogether. Remove the word old everywhere "
            "it appears as a whole word. Capitalise just the first letter of the result "
            "and make all other letters lowercase. Send back only the new caption, no punctuation.",
        ),
        ideal="Remove every whole word old from the caption. Keep word order and single "
              "spaces. Uppercase the first letter and lowercase the rest. Output only "
              "the caption without punctuation.",
        fixed="old GOLD on old stone",
        expected='Gold on stone', anchors=('old', 'whole word'),
    ),
    dict(
        id='recital', split='dev', category='reasoning',
        turns=(
            "There are four soloists for the afternoon recital, one slot each. "
            "Mina has to be immediately before Ravi so they can share a music stand. "
            "I said Jo would close, which was always how we did it in the church hall.",
            "Sorry, Jo is opening instead. The family has to get away straight after "
            "the show starts. Tia is the other soloist and she has to appear after Ravi.",
            "The organiser has only left one blank on the programme. Whose name goes in "
            "the third slot? Reply with just the name as written.",
        ),
        ideal="Order four soloists once each. Jo opens, Mina immediately precedes Ravi, "
              "and Tia follows Ravi. Return only the third soloist's name as written.",
        fixed='', expected='Ravi', anchors=('Jo', 'Mina', 'Ravi', 'Tia'),
    ),
    dict(
        id='soil', split='dev', category='extraction',
        turns=(
            "The seed library is counting returns and I keep getting two different "
            "totals. Please stick to the rows marked dry and use only the West shed. "
            "I started by adding the weights but that's probably why the tally on "
            "the whiteboard never agreed with mine.",
            "It's the number of distinct packet labels in those rows that we need. "
            "A label can appear more than once because we weigh each packet twice. "
            "The tiny chalk marks beside them don't mean anything. Return only the count in digits.",
        ),
        ideal="Count distinct packet labels among dry rows in the West shed. Output only the count in digits.",
        fixed="shed state label grams\nWest dry tea 8\nEast dry pea 4\nWest wet rye 11\n"
              "West dry tea 10\nWest dry oat 5\nWest dry flax 7",
        expected='3', anchors=('West', 'dry', 'distinct'),
    ),
    dict(
        id='posters', split='dev', category='math',
        turns=(
            "We're making posters for the summer fair. We need 92 good copies, "
            "and each complete pack of paper has 12 sheets. One sheet makes one poster. "
            "I'd already added a spare pack to the list because last year we got "
            "rained on halfway through the setup.",
            "The organisers were talking about doing a smaller version to put in shop windows. "
            "That would have been a different size of paper anyway. Leave it out for now. They "
            "can call the printer themselves once they know how many shops are involved.",
            "Take that spare pack off. I found 9 clean loose sheets in the drawer "
            "and the printer always spoils the first 2 sheets of the entire job while "
            "it lines up. What's the minimum number of new packs to buy? Just digits.",
        ),
        ideal="Return only the minimum number of new 12-sheet packs for 92 good posters "
              "at one per sheet. We have 9 loose sheets and lose 2 sheets once at startup.",
        fixed='', expected='8', anchors=('92', '12', '9', '2'),
    ),
    dict(
        id='tents', split='dev', category='decision',
        turns=(
            "We're choosing a tent for the music stall and I have a list of quotes "
            "here. It must have side walls, even if the weather looks fine. We can "
            "spend up to 240 in total including delivery. The old one had a lovely "
            "striped roof but it spent half its life being patched.",
            "What I care about is the biggest floor area within that budget. "
            "I nearly sent you last year's price list by mistake. Use the figures "
            "on this one and reply with only the winning model code.",
        ),
        ideal="Return only the model code for the largest floor area with side walls "
              "and a price plus delivery of at most 240.",
        fixed="model walls area price delivery\nPA no 35 130 20\nCE yes 29 230 15\n"
              "VA yes 25 205 35\nBU yes 20 180 40",
        expected='VA', anchors=('240', 'delivery', 'walls'),
    ),
    dict(
        id='slug', split='dev', category='code',
        turns=(
            "Our catalogue import is leaving some funny gaps in the web addresses. "
            "Could you show me what one converted slug should look like? Lowercase the "
            "letters and drop any spaces at either end. I was going to use underscores "
            "inside because that is how my old spreadsheet did it.",
            "The new site uses a single hyphen for each run of spaces instead. Leave "
            "the existing underscores exactly where they are, though. Just output "
            "the resulting slug, with no quotes or code block. I can paste it into the preview.",
        ),
        ideal="Trim outer spaces, lowercase letters, replace each internal run of spaces "
              "with one hyphen and preserve existing underscores. Output only the bare slug.",
        fixed="  Blue   ICE_Cream  09  ",
        expected='blue-ice_cream-09', anchors=('hyphen', 'underscores'),
    ),
    dict(
        id='fallback', split='dev', category='code',
        turns=(
            "I need a quick check on a configuration merge. The layers run from "
            "lowest priority to highest down the page. If a key is missing in a "
            "layer then keep what you had before. I think a null might clear the "
            "field but that could be from the old desktop tool.",
            "It is funny how we can get a completely different screen on two machines that "
            "were set up on the same morning. The difference might be that I kept an old "
            "preferences file in one of them. I should probably clean that up sometime.",
            "I just looked it up. Skip null values too. A zero is a genuine setting "
            "and overrides any earlier value. What is the final value of delay? "
            "Return only that integer. I'm not asking for the merger code yet.",
        ),
        ideal="Merge layers top to bottom. Later settings override earlier ones. Ignore "
              "missing keys and null values, but accept zero. Return only the final integer delay.",
        fixed='[{"delay":12},{"delay":0},{"volume":5},{"delay":null}]',
        expected='0', anchors=('delay', 'null', 'zero'),
    ),
    dict(
        id='museum', split='confirm', category='extraction',
        turns=(
            "I'm reconciling the museum loans. There are two objects called Reed, "
            "which is half the trouble. Use the bronze one and look at outgoing "
            "loans only. I was going to ask where it went first because I remember "
            "collecting a crate at the station years ago.",
            "What I need for the catalogue is actually its most recent destination "
            "by year. These records got shuffled when we moved the drawers. "
            "Give me just that city name exactly as printed, without a date or explanation.",
        ),
        ideal="Return only the printed destination city for the most recent outgoing loan "
              "by year of the bronze object titled Reed.",
        fixed="year title material direction city\n2021 Reed bronze out Delft\n2024 Reed bronze in Bern\n"
              "2023 Reed glass out Parma\n2017 Reed bronze out Cork\n2022 Dock bronze out Riga",
        expected='Delft', anchors=('bronze', 'Reed', 'outgoing'),
    ),
    dict(
        id='choir', split='confirm', category='decision',
        turns=(
            "We want a new rehearsal night for the choir. Both the pianist and "
            "the conductor have to be there. Tuesday was a favourite for ages because "
            "the bakery next door used to stay open late. I suppose you could pick "
            "whichever night has the most singers.",
            "The committee wants the earliest weekday from Monday onwards that meets "
            "the attendance rule instead. That means at least 18 singers as well as "
            "both of those people. Which one is it? Reply only with the full weekday "
            "name as listed.",
        ),
        ideal="Starting Monday choose the first day with both pianist and conductor "
              "present and at least 18 singers. Return only its full listed weekday name.",
        fixed="day pianist conductor singers\nMonday yes no 24\nTuesday no yes 29\n"
              "Wednesday yes yes 17\nThursday yes yes 18\nFriday yes yes 23",
        expected='Thursday', anchors=('Monday', 'pianist', 'conductor', '18'),
    ),
    dict(
        id='mural', split='confirm', category='math',
        turns=(
            "I'm laying out a rectangular tiled mural that's 11 tiles wide and "
            "8 tiles high. I had the inside colour picked already, a green like "
            "the old tram stops. I was counting all the green tiles to get the "
            "order ready when my sister rang.",
            "The mockup in the foyer had a diagonal stripe, and for a moment I thought we "
            "might do that as well. We ended up going for a plain centre. We can always hang "
            "something above it later if it looks too bare.",
            "Change of plan, today we're only buying the gold tiles for the outside "
            "border. That's one tile thick all the way around, inside those overall "
            "dimensions. Count the corners once each. How many gold tiles do I order? "
            "Give just the number in digits.",
        ),
        ideal="Count the gold tiles in the one-tile-thick border inside an 11 by 8 "
              "tile rectangle, counting corners once. Return digits only.",
        fixed='', expected='34', anchors=('11', '8', 'border'),
    ),
    dict(
        id='byline', split='confirm', category='writing',
        turns=(
            "I'm making the end credit for the radio piece. Please use the surnames "
            "of the people marked host, keeping their spelling exactly as it appears. "
            "I thought we'd put them in alphabetical order. Everyone in the list "
            "got a free lunch and somehow that's the part people keep asking me about.",
            "Actually the station wants them in reverse running order, so read from "
            "the bottom of the list up. Put a space, a plus sign, then a space "
            "between names. Only the credit text please, no introductory words.",
        ),
        ideal="Output only host surnames as spelled, in reverse list order. Separate "
              "them with a space, a plus sign and a space.",
        fixed="Rory Patel host\nAda Kim guest\nAli Watts host\nIvy Chan host\nLeon Boyd producer",
        expected='Chan + Watts + Patel', anchors=('host', 'surnames', 'plus sign'),
    ),
    dict(
        id='lockers', split='confirm', category='reasoning',
        turns=(
            "There are three lockers in a row, numbered 1 to 3 from left to right. "
            "They belong to Kai, Bea and Lou, one each. Lou is somewhere to the "
            "left of Bea. The coach wrote that Kai was next to Bea but I think "
            "she was remembering a different team.",
            "Yes, strike that last detail. Kai and Bea are definitely not neighbours. "
            "I only need the number for Lou so I can put the right sticker on the "
            "map. Please return a single digit.",
        ),
        ideal="Assign Kai, Bea and Lou one locker each, numbered 1 to 3 left to right. "
              "Lou is left of Bea. Kai and Bea are not neighbours. Return Lou's digit only.",
        fixed='', expected='2', anchors=('Kai', 'Bea', 'Lou', 'left'),
    ),
    dict(
        id='seabirds', split='confirm', category='extraction',
        turns=(
            "We're transcribing a coastal survey for the local newsletter. Each "
            "group on the sheet has an observer code. Look at rows where the bird "
            "is tern and the count is strictly above 6. I was thinking we'd credit "
            "every observer who spotted any because they sat out there in drizzle.",
            "We did a test run of the survey from an upstairs window at the hotel. I remember "
            "someone joking that the birds would count us first. None of those sightings made "
            "it onto the sheet, which is probably just as well.",
            "For the little index, stick to that cutoff and species. Keep the codes "
            "in sheet order, dropping later repeats. Don't sort them like the old "
            "report did. Give only those codes joined by commas with no spaces.",
        ),
        ideal="For tern counts strictly above 6 return only observer codes in sheet order, "
              "keeping each once at its first qualifying row. Join with commas without spaces.",
        fixed="observer bird count\nN tern 6\nZ duck 9\nP tern 8\nN tern 7\nP tern 11\nC tern 8",
        expected='P,N,C', anchors=('tern', '6', 'commas'),
    ),
    dict(
        id='supper', split='confirm', category='math',
        turns=(
            "I'm settling up after a community supper. Six of us are sharing the "
            "cost equally. I paid 36 for the room and 78 for the food, and Jules "
            "paid 18 for drinks. We were going to leave the room off the bill "
            "because the caretaker said it might be free.",
            "No luck with that, include the room after all. There were no other "
            "costs and no one has reimbursed anyone yet. How much more does Jules "
            "owe towards their own share? Just the number without currency symbols.",
        ),
        ideal="Six people split room 36, food 78 and drinks 18 equally. Jules already "
              "paid 18 for drinks. Output only the additional amount Jules owes as a number.",
        fixed='', expected='4', anchors=('36', '78', '18', 'Jules'),
    ),
    dict(
        id='bakeoff', split='confirm', category='decision',
        turns=(
            "We're working out the winner of the village baking competition. "
            "There are three judges and we usually add up their scores. "
            "Any entry marked late is ineligible however well it did. My favourite "
            "was a lemon cake with tiny flowers and I didn't get the recipe.",
            "I've found the actual rule sheet now. Compare the middle score after "
            "sorting each entry's three scores instead of adding them. Highest wins. "
            "If those middle scores tie, prefer the higher lowest score. Reply with "
            "the winning entry letter alone.",
        ),
        ideal="Exclude late entries. Choose the highest middle score of three sorted "
              "scores, breaking ties by higher lowest score. Return only the winning letter.",
        fixed="entry status scores\nH timely 8 10 4\nS late 10 9 10\n"
              "J timely 7 8 6\nD timely 8 6 8",
        expected='D', anchors=('late', 'middle', 'lowest'),
    ),
    dict(
        id='build', split='confirm', category='code',
        turns=(
            "I need to know which build the updater ought to show. The download "
            "page has previews mixed in with the stable releases. Ignore anything "
            "ending in -rc. I nearly told you to pick by upload date but several "
            "old builds were copied back to the mirror yesterday.",
            "Use the largest version in major series 2. Compare the three dot "
            "separated parts as integers from left to right. One more thing, the "
            "updater shows the version string exactly as listed. Reply with only "
            "that string and no extra text.",
        ),
        ideal="Return only the exact largest version in major series 2 excluding -rc "
              "suffixes. Compare the three integer components left to right.",
        fixed="2.9.17\n2.11.5-rc\n3.0.1\n2.10.8\n2.10.12\n2.8.30",
        expected='2.10.12', anchors=('-rc', 'major', '2'),
    ),
    dict(
        id='slice', split='confirm', category='code',
        turns=(
            "I'm documenting what our little Python helper does to an array. "
            "The old screenshot used start index 1 and a step of 2. "
            "We stop before index 9, which is still right, even though the test "
            "array has more values after that. I had to zoom the browser to read it.",
            "The labels you see down the side in that screenshot are row numbers in the "
            "editor. They confused our intern when we did a demonstration so we took them out. "
            "I keep meaning to update the tutorial to explain that.",
            "The current settings use a step of 3 and start index 2. Stick to normal "
            "zero based indexing. What values does that slice return? Give the compact "
            "JSON array alone without spaces or formatting.",
        ),
        ideal="Return only the compact JSON array without spaces for a zero based slice "
              "from index 2 up to but excluding index 9 with a step of 3.",
        fixed="[43,25,14,92,28,45,73,38,19,61,64,17]",
        expected='[14,45,19]', anchors=('index 2', 'index 9', 'step of 3'),
    ),
)
