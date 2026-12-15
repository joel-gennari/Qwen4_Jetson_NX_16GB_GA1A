"""New synthetic conversations for independent confirmation. Keys stay on the grading host."""

CASES = (
    dict(id='neighbours', category='code', turns=(
        "I've got a little photo viewer and there's a strip of thumbnails under the main "
        "picture. The left edge keeps going blank. In the old viewer you'd click the "
        "picture at one end and see the pictures from the other end coming round again. "
        "I thought we were keeping that when we switched to Python.",
        "The designer says no wrapping. We want the selected picture itself plus up to r "
        "pictures on each side in their original order. If there aren't enough on one "
        "side, just show fewer there. Don't slide the whole strip over to fill it.",
        "For example, if we open on picture zero and ask for two on either side, "
        "the designer wants it to show just the first three when there are enough. "
        "That looks a bit lopsided to me but she has a good point about having the "
        "same number of clicks in each direction from most pictures. We were going "
        "to add little blank squares on the left, then dropped that idea as well.",
        "It's an ordinary list, i is always a valid zero-based position and r is a "
        "nonnegative integer. Fix the expression in the body. I only want the unindented "
        "return line using exactly the pattern shown, replacing each question mark with "
        "a single decimal digit. Keep all other characters including spaces unchanged."),
        fixed="def strip(xs, i, r):\n    return xs[max(0, i-r+?):i+r+?]",
        expected='return xs[max(0, i-r+0):i+r+1]'),
    dict(id='pollen', category='other', turns=(
        "Could you pick out some entries from a pollination diary? Each row is one day "
        "of observations on a different plot. Only the plots with a full day of data "
        "can go on the panel. I was going to use the plot with the most morning visits.",
        "Actually we're interested in the change from morning to afternoon. Some of the "
        "really busy ones tailed off at lunchtime. We'd like the largest increase in the "
        "number of visits, in absolute numbers of extra visits rather than a percentage.",
        "I mean afternoon minus morning, so a big fall definitely doesn't qualify. If "
        "several full days share that largest increase, include them all in the order "
        "the rows appear. Just the plot names with a single space between them, please."),
        fixed="plot day morning afternoon\nMica full 81 54\nFern short 3 29\n"
              "Salt full 8 19\nCove full 41 52\nLoam full 1 8\nDust full 56 66",
        expected='Salt Cove'),
    dict(id='punchcard', category='code', turns=(
        "Our customer stamp card awards a token for every completed group of 6 visits. "
        "The count started at zero when the shop opened and visits are never removed. "
        "We're importing one day's activity at a time now, in batches. Previously we "
        "only saw one new visit at a time so a yes or no answer was enough.",
        "I used to think the importer gave you the new cumulative total in the second "
        "field. I've checked and it only gives the number of extra visits to add. Both "
        "arguments are nonnegative integers and sometimes the extra count is zero. "
        "There isn't a cap on how many visits can come through together.",
        "The code that calls this already knows how many tokens were awarded for all "
        "the earlier visits. We just need to issue the additional tokens earned by "
        "this batch, including any crossing of a boundary from the earlier partial "
        "group. Which replacement works for every valid input? Only its uppercase letter."),
        fixed="def earned(before, extra):\n    return extra == 1\n"
              "A  return extra // 6\n"
              "B  return (before + extra) // 6\n"
              "C  return (before + extra) // 6 - before // 6\n"
              "D  return int(before % 6 + extra >= 6)",
        expected='C'),
    dict(id='parade', category='other', turns=(
        "The signs for the lantern parade are going up on both sides of the street. "
        "There are 13 poles on each side and the plan we sent around yesterday had "
        "a pair of signs on every pole. We were estimating the weight for the van. "
        "The driver has sorted that out, so you can forget the weight.",
        "A couple of changes. The two poles nearest the bridge on each side have "
        "to stay completely clear. Each of the other poles still gets a pair. "
        "The first draft also included 10 signs inside the hall which the hall "
        "committee are now printing themselves. Leave those out of this order.",
        "There are 5 usable signs left in our store and we want to end up with "
        "3 spares in addition to what's going on the poles. How many new individual "
        "signs should we print for our order? Reply with just the digits."),
        fixed='', expected='42'),
    dict(id='tiebreak', category='code', turns=(
        "There's a point in the reading app where it jumps to the next bookmark. "
        "I've attached the four replacement lines that made it through review. "
        "It's Python and the bookmark list is sorted from smallest page number to "
        "largest. Several people can bookmark the same page, so repeats are legal. "
        "The caller uses the returned position to display the author's note.",
        "My original ticket said a bookmark on your current page was fine, even "
        "if there were several of them. I was thinking of the button that opens "
        "the list. The one we're fixing now must jump strictly past the current "
        "page, to the first bookmark on a later page, keeping the earliest list "
        "position if several notes share that later page.",
        "There's also the empty document screen. I didn't remember that this "
        "helper runs there until I tried it this morning. If there's nowhere to "
        "jump, including when there are no bookmarks, return the length of the "
        "list. Pages are integers. We need a zero-based index and the caller "
        "checks the bound before indexing. Which line works in every case? "
        "Just the uppercase option letter, please."),
        fixed="from bisect import bisect_left, bisect_right\n"
              "def jump(marks, page):\n    return 0\n"
              "A  return bisect_right(marks, page)\n"
              "B  return bisect_left(marks, page)\n"
              "C  return bisect_left(marks, page) + 1\n"
              "D  return min(len(marks) - 1, bisect_right(marks, page))",
        expected='A'),
    dict(id='weatherboard', category='other', turns=(
        "Could you tidy up the notice we're putting at the entrance to the swimming "
        "pool? That semicolon was put there to separate the two halves of the message. "
        "We've decided to give the information after it first. Don't change the order "
        "of words within either half.",
        "I said to use a comma in the new version because I thought there'd be a "
        "picture between the halves. There isn't. Use a full stop and one space "
        "between the two halves instead. Both sentences should start with a capital "
        "letter and end in a single full stop. Leave the other letters and numbers "
        "as they are. Only the finished notice on one line, without quotes."),
        fixed='Gate 4 opens at noon; passes go on sale at ten.',
        expected='Passes go on sale at ten. Gate 4 opens at noon.'),
    dict(id='dial', category='code', turns=(
        "I'm porting a label generator to Python. The input is a whole number of "
        "steps, which can be negative. Station numbers on this dial run from 1 "
        "through 12, with the next step after 12 going back to 1.",
        "We originally talked about the pointer starting on 1, but the photograph "
        "shows it sitting on 9 at zero steps. Positive steps increase the number. "
        "The operator can make as many turns in either direction as needed.",
        "Fill the two missing constants in the Python expression using exactly one "
        "decimal digit for each. Reply with the completed unindented return line "
        "only, preserving every other character and using no code fences."),
        fixed="def station(steps):\n    return (steps + ?) % 12 + ?",
        expected='return (steps + 8) % 12 + 1'),
    dict(id='jewels', category='other', turns=(
        "We've got four brooches loaned to the local history room and I'm trying "
        "to work out who lent which one before we set out the little name cards. "
        "Each of Dina, Hugo, Lee and Vera lent exactly one brooch and we have "
        "exactly one each of ruby, pearl, amber and jade. Dina says hers was "
        "neither ruby nor pearl. I had put Hugo against pearl on my pad.",
        "That was my handwriting, not a note from Hugo. I rang him. He lent "
        "either the ruby or the jade one. Lee remembers picking up the pearl "
        "one when we packed up, so I wondered whether that was his. But then "
        "he said he was carrying it for somebody else. Lee lent the amber one.",
        "When we did the display last spring someone came round and photographed "
        "the whole cabinet so we could put everything back the same way afterwards. "
        "I found the photo but you can only see the edges of the cards. There is "
        "a lovely one of Vera in the paper wearing a ruby necklace from another "
        "collection. Different event altogether. Sorry, I keep getting distracted.",
        "I've managed to match up three envelopes and the only name card I'm "
        "writing now is for the ruby brooch. Which lender's name should I put "
        "on that one? Just the name exactly as given."),
        fixed='', expected='Hugo'),
    dict(id='dock', category='code', turns=(
        "I'm looking at a reservation bug for the shared loading dock. A truck "
        "occupies the dock from arrival up to but excluding departure. Two "
        "trucks can swap over at the same instant. We have two reservations "
        "to compare and the inputs are all integer minutes on the same day.",
        "I nearly told the team we could assume arrival always came before "
        "departure. Then I remembered the placeholders in the calendar while "
        "the bookings are pending. Arrival can equal departure and those zero "
        "length bookings occupy no time at all. Arrival is never later than "
        "departure. Either booking can come first.",
        "The first example I got from dispatch had one truck booked from minute "
        "20 to minute 50 and a changeover at 50. The second was a placeholder "
        "at 35, right in the middle of that first booking. They want both those "
        "examples to work before I hand it back for the next release.",
        "The existing caller is asking whether the two bookings actually share "
        "any occupied time. Pick the one return statement below that always "
        "gets it right in Python. Reply with just its uppercase letter."),
        fixed="def conflict(a_start, a_end, b_start, b_end):\n    return False\n"
              "A  return a_start < b_end and b_start < a_end\n"
              "B  return max(a_start, b_start) <= min(a_end, b_end)\n"
              "C  return a_start <= b_start < a_end\n"
              "D  return max(a_start, b_start) < min(a_end, b_end)",
        expected='D'),
    dict(id='shoebox', category='other', turns=(
        "We're arranging five boxes of old postcards on a shelf. Each box is "
        "labelled with one letter. I wrote down the starting order before we "
        "started moving things and that's the line I'm sending. Read it left "
        "to right. The positions start at 1 on the left.",
        "First we swapped the boxes in positions 2 and 5. Then we lifted the "
        "box marked K right out of the row. I thought we put it back immediately "
        "before P. My sister has a photo though, and she's quite right, it went "
        "immediately after P. The rest just closed up or shifted over as needed.",
        "I was going to describe what happened on the other shelf as well, but "
        "that can wait. The very last change on this shelf was to reverse the "
        "order of the leftmost three boxes without touching the other two. "
        "Can you tell me the final order? Just the five letters together, "
        "left to right, no spaces or punctuation."),
        fixed='K M P A T', expected='KPTAM'),
    dict(id='inventory', category='code', turns=(
        "Our stock screen uses SQLite and the report counts the number of "
        "different products in a depot. The table is one row per counted bin "
        "with the product code and how many pieces were left in that bin. "
        "Each bin has one product. Quantities are nonnegative whole numbers "
        "and no field is ever null. Two bins can have the same product.",
        "I mentioned wanting the total pieces when we looked at this on "
        "Monday. That's for another screen. Here we're counting distinct "
        "product codes that appear in at least one bin with something left "
        "in it at the East depot. Empty bins elsewhere don't disqualify "
        "a product. A product held only at West shouldn't count either.",
        "The list can be empty and then the result must be zero. Which one "
        "of the proposed SQLite queries gives the right single count for "
        "every allowed table? Output only its uppercase letter."),
        fixed="CREATE TABLE bins(depot TEXT NOT NULL, code TEXT NOT NULL, qty INTEGER NOT NULL)\n"
              "A  SELECT COUNT(code) FROM bins WHERE depot='East' AND qty>0\n"
              "B  SELECT COUNT(DISTINCT code) FROM bins WHERE depot='East' AND qty>0\n"
              "C  SELECT COUNT(DISTINCT code) FROM bins WHERE depot='East'\n"
              "D  SELECT COUNT(DISTINCT code) FROM bins WHERE depot='East' OR qty>0",
        expected='B'),
    dict(id='passport', category='other', turns=(
        "The students get a stamp for each different workshop they visit. "
        "The names on their cards get smudged so we're working with the "
        "little codes on the attendance sheets. They're all uppercase. "
        "There are three workshops in this set and I'd like the students "
        "who earned exactly two stamps. Some people visited the same room "
        "twice and got written down again.",
        "I had suggested a list in order of arrival for the certificates. "
        "It turns out we don't even know which room opened first. Let's "
        "do alphabetical order by code instead. The rows in the material "
        "each give a room name followed by every recorded student code.",
        "Actually I might do the certificates on coloured paper. The first group "
        "got plain white ones and you could hardly see the embossed stamp. The "
        "volunteer with the fancy printer has already made a sample with student "
        "code S on it but we picked that letter at random to check the font size. "
        "We still have to check which students are entitled to one.",
        "One correction from the supervisor before you count. The final Q "
        "in the Dye row is a transcription mistake. Remove that entry, "
        "leaving every other occurrence as printed. Return only the "
        "qualifying codes separated by commas without spaces."),
        fixed="Clay T Q E V E\nDye M T E M Q\nGlass V E S M",
        expected='M,T,V'),
)
