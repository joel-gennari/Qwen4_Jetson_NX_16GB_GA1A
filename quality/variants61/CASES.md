# Round 61 · Can a higher precision or a checked example help Qwen4 select a repair?

**15 December 2026 · Frozen local screen** · [Device plan](PLAN.md) · [Tasks](cases.py) · [Independent checks](test_cases.py)

## What changes

Compare IQ1_M with IQ2_XXS on the same 12 new Python problems. Hold the runtime configuration and evidence fixed within each precision comparison. Separately, within each precision on boost, compare the original prompt with a fresh request that adds one checked caller example. The example appears immediately before the choice menu. Alternate which condition goes first across questions. Every condition gets a single first attempt, with the same reasoning and answer allowances. Keep the original request intact. No grades, test failures, earlier outputs or answer letters go back to the model.

Hypothesis 1 is that extra precision can improve repair selection. Hypothesis 2 is that showing concrete caller behaviour can reduce mistakes even at the current precision. Keep the original working profile available throughout. If a candidate fails admission, fidelity or resource checks, stop its trial and leave that comparison incomplete. The device procedure and specific runtime controls are separate from the question bank.

## What counts

Each question shows two files, the intended behaviour and four possible replacements for one missing expression. The caller sets part of the contract. The questions cover bucket boundaries, ordering, signed fields, invoicing, reversed slices, occupancy, missing values, cycles, bit masks, grouping, rounding and text parsing. Each letter is correct three times. The model gets all four options and no indication of the correct one.

- Count a solve only for a normally completed reply whose stripped text is exactly the correct uppercase letter. Count a different valid letter as wrong. Count any other completed text as a format failure. Report cutoffs and transport failures separately. Never run a reply.
- Report the number solved out of 12, paired gains and losses, format failures and time. Keep the unassisted and example conditions separate. The direct comparison is primary. A promising result requires more direct solves without more format failures or cutoffs under the same constraints.
- One changed result moves the score **8.33 percentage points**. This trial cannot establish a four-point coding difference. It measures recognition of a correct candidate in a supplied file pair. It does not establish the ability to find files, author patches or fix an entire repository. Require fresh independent tests before changing any default.

## Check the answer key

Run from the source root with `python3 -B -m unittest discover -s quality/variants61 -p 'test_cases.py'`. The [tests](test_cases.py) parse every completed source variant and compare the syntax of the four displayed expressions with the hand-written test implementations. Across the 12 tasks there are 1,137 inputs, each checked against four candidates. Exactly one option per task passes all its checks. Independent caller oracles check the 12 visible examples separately. The digest test freezes the ordered prompts, examples and answer sequence. It uses UTF-8 with a single line feed between prompts or examples and no separator between answer letters.
