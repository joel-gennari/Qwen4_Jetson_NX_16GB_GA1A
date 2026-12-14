# Opus 5 search · 14 December 2026

The objective was to find one verifiable error for a [paired GA1A check](../design48/README.md). The search stopped at the first miss. **Four correct, one wrong** describes this sequence only. Each problem had two independent reference methods. The [observations](observations.json) include the exact synthetic requests and short responses, without reasoning, account details or conversation links.

Each eligible task used a fresh thread in the private comparison project. The only setup requested READY and no tools. The active worker was checked for Opus 5 Medium. The initial attempt at a different ring problem used Opus 5.5 despite the coordinator selection, so it was excluded. No request was retried for credit.

| Seed | Question | Reference checks | Opus 5 |
| --- | --- | --- | --- |
| 4802 | [Nonadjacent lamp sets](ring.py) | Enumeration and recurrence | 312, correct |
| 4811 | [Lowest round-trip fare](tour.py) | Permutations and dynamic programming | 236, correct |
| 4812 | [Conditional probability](doors.py) | Enumeration and weighted counts | 2/3, correct |
| 4813 | [Characters at fixed offsets](positions.py) | Slicing and scanning | All 16 letters correct |
| 4814 | [Lengths of repeated letters](runs.py) | Seeded lengths and grouping | Runs 2, 5 and 6 each two too long |

For the last question the displayed input matched the generated prompt. Splitting on the other letter confirmed the seven lengths a third way. The discrepancies survive ignoring spaces. Counting long runs without tools is a narrow test. It does not measure coding performance or explain the model's internal cause of error.

Run `python3 -B -m unittest discover -s quality/quiz48` from the root to check the generators and recorded outcomes offline. All prompts here are used.
