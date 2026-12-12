# Exact Python results on boost · 12 December 2026

[Predeclared comparison](../IMPROVING.md#next-local-comparison) · [Cases](cases.py) · [Independent references](test_cases.py)

Compare the deployed Off and native Low modes on 24 fresh single-turn tasks. Each category has six examples and leads with each mode three times. Only the user message goes to the model. The boost template adds a [reminder](../../jetson/contracts16/README.md) to Off on these requests. Low has a different header and no reminder, so this compares the whole modes. Greedy seed 1, presence penalty 1.5, no prompt reuse, 3,072 total tokens, 1,536 reasoning allowance for Low and 90 seconds per request. Stop on deadline or a broken stream. Exclude server wake and template probes from request time.

Score exact ordered integer lists only after a normal stop. A fence, wrapper, boolean or float fails the format check. Discard explanations, malformed text and reasoning. Keep a signal for reasoning, timing, route and parsed integer lists. One invocation per task and mode. Solves per hour extrapolates from the summed wall seconds for all requests in each arm, including failures. A higher solve rate on short expressions does not establish a higher real patch rate.
