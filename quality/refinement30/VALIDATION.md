# Secondary check on the successful answers

13 December 2026. An answer could pass the 82 primary tests while missing an edge case. Before seeing any model answers, freeze a second check for **every** first-pass solve, with no further model calls. The [primary scores](PLAN.md) stay separate.

Compare the submitted function against an [independent interpretation](test_independent.py) of the requirements on lists of length zero through four over −2, −1, 0, 1, 2 and 41, with k from 1 through 5. Exclude inputs already used directly or as half of a caller test. This targets empty inputs, ties, signed IDs, short histories and the overtime threshold. It cannot establish correctness on all lists.

Count a confirmation only if every added check passes. Report any lost solves and worker errors separately. Keep these secondary checks out of primary timing. After inspecting all synthetic submissions as text, use the [restricted Mac worker](../grade.py) and [validation driver](validation.py). Stop on identity mismatch or worker failure. No Jetson changes, retries or answer selection.
