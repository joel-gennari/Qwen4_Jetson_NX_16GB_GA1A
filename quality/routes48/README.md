# Request routing · 14 December 2026

**Keep the revised local matcher for further testing.** On 60 fresh synthetic requests with no leading command, the previous matcher chose the intended route 30 times and the revised matcher 46 times. All 16 changes fixed prior errors. Seven explicit choices worked in both versions. A correct route can still produce a poor answer. No model was run in this comparison.

| Expected workflow | [Development](dev.json) before → after | [Confirmation](confirmation.json) before → after |
| --- | ---: | ---: |
| Design critique | 3 → 10 / 10 | 3 → 10 / 12 |
| Frontend implementation | 3 → 10 / 10 | 6 → 10 / 12 |
| Interface wording | 5 → 10 / 10 | 5 → 6 / 12 |
| General | 9 → 15 / 15 | 11 → 14 / 18 |
| Mixed or unclear, stay general | 4 → 5 / 5 | 5 → 6 / 6 |
| Explicit command | 7 → 7 / 7 | 7 → 7 / 7 |
| Total including commands | 31 → 57 / 57 | 37 → 53 / 67 |

The previous matcher could veto a request because the user asked to leave the API alone. The [revision](../../chat/specialists.py) ignores excluded changes only when classifying, recognizes more direct UI requests and filters more unrelated software work. The original text, including every constraint, still reaches the model.

The [development prompts](dev.txt) informed these rules. The [confirmation prompts](confirmation.txt) were written at the same time by the same author, frozen before scoring and evaluated once after choosing the revision. They are a deliberately difficult English selection, with no estimate of production frequency. The [plan](PLAN.md) and [hashes](frozen.sha256) record the comparison. Exclude both banks from future independent comparisons.

## Remaining errors

Of 36 specialist requests in confirmation, 26 selected the correct specialist, nine stayed general and one feedback-only request selected frontend. Six of the nine misses involved wording, including a renamed button, a caption and a success toast. False activations on general or mixed prompts fell from eight to four across 24 requests. Remaining failures involved an HTML library, a terminal menu, a service design and a translation tool. Test new wording paraphrases and cases where the same word describes UI or infrastructure. A user can still choose the specialist or use `/plain`.

## Delivery

The [dry run](test_pathways.py) verified all 67 recorded choices across four paths, including mistakes. Browser planning and answer assembly preserved the task, fixed input and attachment. The plain editor, Cline task and Cline continuation kept system and developer instructions intact, applied the expected guidance to the task once and preserved tool messages. Decoy content in these channels did not change the selection. These 268 checks cover request construction only.

## Reproduce

Run in the checkout with the published baseline commit available. Each prediction string has one letter per input line, with G for any general response. The matcher digest covers the rules between the command table and the guidance lookup, independent of changes to the profile text.

```sh
(cd quality/routes48 && shasum -c frozen.sha256)
for split in dev confirmation
do
  sh quality/routes48/compare.sh "$split" | python3 -B -m json.tool | diff -u "quality/routes48/$split.json" -
done
python3 -B -m unittest discover -s quality/routes48
python3 -B -m unittest discover -s chat -p test_specialists.py
```

## Second revision

After the first screen, we used both original banks for development. A separate author prepared [50 more requests](holdout.txt) before seeing the revised rules. They had earlier context about the original classifier. The [follow-up](FOLLOWUP.md) tested phrasing around labels, captions, usability and feedback-only requests, with exclusions for terminal applications, HTML tooling and service design.

| Exact matches | Released | First revision | Second revision |
| --- | ---: | ---: | ---: |
| Critique | 3/10 | 3/10 | 5/10 |
| Frontend | 3/10 | 3/10 | 5/10 |
| Wording | 3/10 | 4/10 | 5/10 |
| General or mixed | 18/20 | 18/20 | 19/20 |
| All requests | 27/50 | 28/50 | 34/50 |

Keep the second revision. In this [holdout](holdout.json), it missed half the requests for a specialist and mistook a caching question for a design review. All 124 earlier prompts now match their labels. Those are regression checks only. The expanded pathway test exercises all 174 requests through four delivery paths.

Use revision 99c3b6f for the original reproduction commands and frozen files above. Use 61308d7 for the second revision and its holdout hashes. For the holdout use the same scorer with each version of specialists.py on PYTHONPATH, running from the root with the score module on the path. Call `score.summary('holdout')` and compare its output with the corresponding record. The labels and predictions are in file order.


## After live delivery tests

A payment message used “might” to describe uncertain delivery. The first two revisions treated the task itself as hypothetical. Restrict that filter to hypothetical actions and exclude caching strategy questions. [Rechecking](regression.json) fixed one known false activation in the second bank and preserved the other recorded choices across 174 requests. This is a regression check after seeing the errors. Do not use it to estimate accuracy on unseen requests. Keep the manual commands available.

The current [delivery suite](test_pathways.py) also checks all 25 combinations of system default and task override in plain editor chat, a new Cline task and a continuation. All 75 preserved the original system and developer instructions, selected the expected guidance and left tool results untouched. Together with 174 × 4 recorded delivery cases, these make 771 offline construction checks. See the [live comparison](../design48/README.md) for actual model calls. The command matrix tests routing, not whether the model follows every instruction.
