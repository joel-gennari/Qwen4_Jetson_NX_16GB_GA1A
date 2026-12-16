# Round 89 · Changing your mind while GA1A writes HTML

The terminal can start its answer sooner by processing a stable part of the prompt once. Reusing the actual drawing is a different experiment. See the [measurements](../../results/2026-12-16/lab-89/measurements.jsonl). Only aggregate fields, timings, counts, fixed task labels and response digests were collected. No generated HTML was executed or saved.

## Typing a whole request

The [replay](replay.py) drove the real terminal client and loopback gateway. It typed every character 79–127 ms apart and waited for the first inline SVG and at least 220 characters of visible draft. It then backspaced at 55 ms per character, replaced the object and continued typing instructions about the shirt, title and output format. The final text and committed history had to agree. The one-second guard covered the replay client. The warm Jetson ran the existing boost72 profile, 32K slot and r88 router with greedy decoding, thinking off and the same 3,072-token output allowance.

| Change | Pause before Enter | Original attempts | New attempts | Original first text | New first text |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kite to light | 100 ms | 44 | 5 | 2,446 ms | 1,736 ms |
| Light to kite | 350 ms | 45 | 5 | 2,210 ms | 1,487 ms |
| Kite to light | 750 ms | 48 | 5 | 2,269 ms | 1,079 ms |

These alternating pairs isolate the scheduler. A preview attempt includes a busy retry. Some attempts never reached inference. Waiting 180 ms through ordinary spaces avoided dispatch on nearly every word. A sentence ending starts the next attempt after 12 ms. The submitted turn reused the final preview in all three candidate runs and none of the controls. All six answers had the requested title, an SVG and a blue colour signal. The colour test is a heuristic. Completion still took 21–23 seconds. Each revised answer shared only 47 leading characters with its superseded draft.

## Reusing a stable prefix

The [next comparison](suffix.py) holds the new scheduler fixed. A single edit supplies a common lead, then the subject and changes are typed at the same cadence. The edit begins once the previous draft contains an SVG and at least 200 visible characters. Both arms use disposable loopback gateways on the same model. The control appends automatic guidance, leaving most of the model input after the changed word. The first candidate moves long guidance to the beginning of the same user message. The last candidate also labels the user request so its constraints are distinct. The user text, role and history are unchanged. The optimization applies to long automatic guidance in fast mode, independent of scene, domain words and edited position. The current threshold is 960 characters, a heuristic for the existing 192-token checkpoint floor. It does not change the template, the checked planner, manual selection, ordinary API or Cline.

| Revision | Pause | First text before | First text with label | Revised phrase with label | Complete with label |
| --- | ---: | ---: | ---: | ---: | ---: |
| Add at night | 100 ms | 1,739 ms | 347 ms | 944 ms | 10.10 s |
| Replace night with daytime | 350 ms | 1,508 ms | 106 ms | 930 ms | 9.67 s |
| Extend light to light blue balloon | 750 ms | 1,102 ms | 7 ms | 367 ms | 9.76 s |

First text starts at the first nonempty model output after Enter, even a code fence. Timing excludes SSH and screen drawing. The phrase can first occur in a title. Pauses and requests differ between rows, so they do not establish the effect of varying the pause alone. The first candidate reused 367 tokens but produced nine shapes for the eight-shape daytime request. The three labelled replays reused 375 of 402–403 tokens and produced eight shapes each. These replays reuse the same controls and are development evidence.

### Fresh scenes

Three new matched pairs compared the labelled prefix with the existing order under the same scheduler. The backpack in rain, boat at dusk and dog with a red striped scarf all had the expected SVG title, closed SVG markup and no script tag in both arms. **Neither arm respected the eight-shape limit on any fresh scene.** Counts were 22, 14 and 21 in the control, then 19, 14 and 14 with the labelled prefix. A correct title is not evidence of visual correctness.

| Change | First text A → B | Requested phrase A → B | Complete A → B |
| --- | ---: | ---: | ---: |
| In the rain | 1,754 → 349 ms | 2,654 → 3,458 ms | 21.95 → 18.87 s |
| Dawn to dusk | 1,463 → 100 ms | 2,504 → 1,065 ms | 16.48 → 13.18 s |
| Red to red striped scarf | 1,109 → 7 ms | 2,078 → 555 ms | 21.28 → 17.01 s |

All three first-text measurements improved. One requested phrase appeared later. The different outputs also had different lengths. These measurements do not imply a change to GPU generation speed. Across the guarded lab runs, including preliminary checks, 711 samples peaked at 48.47 °C with at least 1,828 MiB available.

### Installed terminal check

A separate SSH replay used both changes on GA1A 1.9. It waited for SVG output, removed “light”, typed “kite” and the rest of the longer request, then waited 350 ms before Enter. First content arrived 304 ms after Enter, “kite” appeared at 2.216 s and the closing SVG tag arrived at 17.790 s. The submitted turn reused the preview, including 343/399 cached prompt tokens, and produced 973 tokens. The client guard measured 47.44 °C peak with at least 1,976 MiB available. This is one end-to-end observation.

## Editing completed code in memory

The [snapshot trial](snapshot.py) generated one compact SVG and then tested three independent changes to the same 774-character source. Unlike the typing runs, the original answer had finished. Each arm prefills the same old exchange before timing. The redraw arm requests the complete new answer. The other arm asks Qwen in a single call to choose a redraw or supply small literal edits. Each anchor must exist exactly once in the original and all spans must be disjoint. A failed check or redraw decision incurs the cost of generating the answer again. The original draft never goes into the user's history.

| New scene | Redraw | Decide and edit | Source characters retained |
| --- | ---: | ---: | ---: |
| Light at night | 9.315 s | 2.679 s | 679/774 |
| Light during the day | 8.066 s | 3.736 s | 616/774 |
| Light blue balloon | 7.522 s | 4.071 s | 608/774 |

Two preliminary generations failed the source screen. The final lab accepts an isolated SVG inside an HTML wrapper, allows XML comments and labels an authored fallback separately. The measured run used the generated draft for all six requests. Its initial generation took 9.343 s. Both strategies started from a warm context. Those costs are excluded from the table. The model selected an edit in all three cases. The structural checks required a matching title, parseable SVG, bounded shape count and a change beyond the title. They cannot establish that the boy stayed unchanged or that the object, shadows or grip look correct. This is one small example per change, with no output-equivalence guarantee. Keep automatic snapshot edits out of the serving path. Test more domains with independent checks and deliberate failed edits before considering a default.

## Reproduction

Run the report from the checkout root. The device clients require the guarded private trial setup, matching installed releases, a free slot and an exclusive runtime lock. They must never be used against an active conversation. The scheduler control is 1.8. The candidate client is the 1.9 typing module copied privately as candidate.py. The first stage uses the unlabelled prefix, stageb uses the labelled build. The fresh set uses stageb and a new scene in each pair. Use the AB, BA, AB order. All examples are now used.

```sh
python3 -B -m unittest discover -s jetson/typing89
python3 -B -m jetson.typing89.report results/2026-12-16/lab-89/measurements.jsonl
```
