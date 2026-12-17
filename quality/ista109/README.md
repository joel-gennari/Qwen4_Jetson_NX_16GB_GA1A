# Round 109 · Concise ISTA guidance at fixed Short

[Round 108](../ista108/README.md) gained five strict solves with Short, but lost three valid response formats. Test whether a short task-specific check followed by the original final output rule helps the model deliver the right result. For patch choices test a boundary, for maths verify the quantity, and for logic organise the alternatives into disjoint cases. This compares the compact prompt as a whole. Length, content and instruction order are not independently identified.

Use the six previously reserved tasks plus [four fresh logic problems](study.py). All ten are unseen before this experiment. Alternate guided Short and compact Short in both orders over ten pairs. Use exactly the [previous setup and rollback](../ista108/README.md) with ISTA only. Hold the contract, seed, routing, 512 thinking and 768 total budget fixed. Keep all prompts and grades independent of observed answers, with no retries or tools. Grade strict whole answers on the Mac. Count normal stops only and charge invalid formats and cutoffs separately. Check thinking signals on every request.

A gain of two or more strict answers with no extra delivery failures, no signal mismatches and no losses on patches or maths earns another separate test on new work. Otherwise retain the original settings. Record total request seconds for each arm. Never change the deployed model or harness on this evidence.

Run `python3 -B -m unittest discover -s quality/ista109` and `python3 -B -m quality.ista109.bundle "$scratch/NAME"`. Use the same monitored compare command, with only index 1 present. Check owner recovery before collection. Run `python3 -B -m quality.ista109.report "$results"`.
