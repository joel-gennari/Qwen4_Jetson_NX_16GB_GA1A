# Round 140 · ISTA Quick, live typing and Moon Duel

The interactive [workstation](../../../ga1a_os/PROJECT.md#model-selection) now starts with ISTA 32K Quick on a prepared, idle Jetson. Use `ga1a --qwen4` to skip the switch. The original gateway and signed Jetson installation remain unchanged. Browser and API access pause during ISTA use. Returning to Qwen4 renews access credentials.

## Quick replies

We asked whether brief formatting guidance would improve exact answers without losing correct results or appreciably increasing latency. The comparison used a single loaded ISTA 32K slot with thinking off, the same sampling settings and no chat history. Each request received the previous ISTA prompt and a candidate prompt in alternating order. Timings start on the Jetson and exclude SSH and preview. See the [aggregate measurements](summary.json).

| Synthetic set | Exact replies before → after | Median first text | Median complete reply |
| --- | ---: | ---: | ---: |
| 12 [earlier short questions](../lab-139/README.md#chat-prompts) | 8 → 11 | 401 → 467 ms | 551 → 584 ms |
| 12 fresh short questions | 6 → 12 | 381 → 448 ms | 552 → 569 ms |
| Four earlier everyday questions | Manual review only | 368 → 418 ms | 1.68 → 1.58 s |

The [Quick harness](../../../ga1a_os/ista_harness.py) kept each question and used a short plain-text instruction for exact answers or a brevity reminder for everyday questions with length constraints. We ignored case, outer whitespace and terminal periods for exact scoring. Markdown and extra explanations counted as misses. All four everyday replies remained relevant. This measures formatting on a small development sample. It cannot establish general factual accuracy.

**A regression and a correction.** The candidate gave four digits when asked for the last three characters of an identifier. The original included the correct suffix in a long explanation. We added a local check for explicit first or last character and digit requests on a single ASCII identifier. The harness supplies the computed slice as evidence to ISTA. The model still generates the visible reply. In subsequent terminal tests the affected request, two other affected prompts and three additional examples returned the expected slices, including leading zeros. These are follow-up checks. The table retains the original scores.

### Fresh short questions

The fresh questions and scoring keys were fixed before loading the model. These cases are now used.

1. Reply with just the first three characters of VT53R.
2. How many t's are in attitude? One digit.
3. Which is heavier, 900 g or 1 kg? Just the heavier weight.
4. What is 12% of 250? Number only.
5. In 'City = Oslo, Dock = 27' which city is listed? Only the name.
6. Which month follows September? One word.
7. Does an octagon have seven sides? Reply yes or no.
8. A timer starts at 18:56 and runs for 17 minutes. Answer with the end time only.
9. Translate 'good morning' to Italian. Just the translation.
10. Return only the last two digits of 8804.
11. Which is smaller, 7.12 or 7.2? Answer with just the number.
12. My pen is blue and my cap is red. What colour is the pen? One word.

## Game decisions

The [pilot](../../../ga1a_os/moon_pilot.py) now asks for a capital letter on the first request, using the instruction from the [previous retry comparison](../lab-139/README.md). On 12 new states every first move was recognised and 11 matched the cue. In the ninth state the pilot retreated instead of sliding backwards. Median response time was 621 ms including busy checks. We waited 60 ms after each move. These are fixed states, so the timing excludes screen drawing and the SSH round trip.

Each row below contains projected player lane, threat, ledge limit, ticks to fire, ticks to impact and the allowed choices for scoring.

```text
  1   0   1  15  17   J
  2   2  -1  18  27   S
  0   2   1  13  23   B
  1   1   0  47  40   AR
  0   0   0  17  30   J
  1   2   0  53  18   BS
  2  -1  -1  16  -1   S
  2   0   0  50  52   AR
  0  -1   1  12  -1   B
  2   0  -1  52  41   J
  0   2   0  14  20   BS
  1  -1   1  61  -1   AR
```

## Live workstation checks

Two scripted Mac terminal sessions used the packaged launcher and the Jetson. Default startup took 33.6 s to reach the first prompt in one run. The other launched Qwen4 explicitly and switched through the model command. We observed previews before Enter, an edit during generation, continuation of an in-flight answer and recall of a submitted word after a game. The first Ctrl-T input reached the terminal too early. Repeating it with the composer active changed Quick to Standard for one turn and restored Quick on the next. Live off waited until Enter and live fast restored previews.

Both scripted matches used actual ISTA decisions and movement inputs. The game reported response times from 561 to 808 ms across the two runs. Both matches returned to chat with no invalid-move or connection failure screens. These short sessions check integration. Difficulty over a long human match remains unmeasured.

The [preview](../../../ga1a_os/ista_preview.py) holds visible fragments in memory and limits reuse to the same prompt, guidance, thinking mode and history. Cancelled drafts cannot be committed. Project work and the game use separate requests. The [local tests](../../../ga1a_os/test_ista_live.py) exercise cancellation, submission during streaming, incomplete replies, history isolation and fallback. The original Qwen4 service and gateway were restored after the checks.
