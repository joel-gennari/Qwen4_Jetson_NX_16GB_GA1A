# Round 139 · Quick chat and Moon Duel

**Keep Qwen4 Fast at startup.** ISTA 32K with `/think off` was competitive for short answers. The smaller ISTA 8K profile took longer to start answering on this workload. Qwen4 also has [live typing](../../../ga1a_os/LIVE.md) and is the only profile currently connected to `/play`.

## Quick replies

Medians on the same Jetson Orin NX 16 GB with thinking off. Each model saw the same 16 user questions. The time to the first visible text matters when reading a streamed answer. The complete time matters when waiting for a short result.

| Question set | Qwen4 32K Fast | ISTA 32K Off | ISTA 8K Off |
| --- | ---: | ---: | ---: |
| First text on 12 short questions | 0.405 s | 0.412 s | 0.632 s |
| Complete short reply | 0.526 s | 0.560 s | 0.791 s |
| Correct answer present on manual review | 12/12 | 12/12 | 12/12 |
| Exact answer after normalisation | 11/12 | 8/12 | 7/12 |
| First text on four everyday requests | 0.377 s | 0.373 s | 0.631 s |
| Complete everyday reply | 1.209 s | 1.689 s | 2.052 s |

Most of the extra ISTA mismatches were bold Markdown around a correct answer. All three profiles added prose when asked for the last three characters of an identifier. That reply took 0.83 s on Qwen4, 4.39 s on ISTA 32K and 4.74 s on ISTA 8K. ISTA 32K took over four seconds on both repeats as well. The four everyday replies from each profile were relevant on review. This sample is too small to establish broader factual reliability.

On the **first four questions only**, ISTA 32K took a median 0.41 s to start answering with thinking off and 1.57 s on Standard (512). The complete replies took 0.63 s and 1.86 s respectively. Standard returned just the requested suffix on the identifier question.

## Would Moon Duel work?

| First response to 12 arena states | Qwen4 32K Fast | ISTA 32K Off | ISTA 8K Off |
| --- | ---: | ---: | ---: |
| Median time including slot checks | 0.591 s | 0.646 s | 0.912 s |
| Recognised moves | 12/12 | 1/12 | 1/12 |
| Moves matching the cue | 12/12 | 0/12 | 0/12 |

Both ISTA profiles opened 11 responses with `#`. The pilot reads the first nonempty fragment so a later letter cannot rescue those answers. In the remaining state ISTA chose to retreat when the cue called for a slide. The 32K profile was close to Qwen4 in latency. Returning a usable move was the main obstacle.

**The existing retry prompt changed the result.** We ran all 12 states again on Qwen4 and ISTA 32K, appending the [pilot’s retry instruction](../../../ga1a_os/moon_pilot.py) from the start. It asks for only the capital letter of an available move. Both models returned **12/12 recognised moves and 12/12 matches to the cue**. Median time was 0.623 s for Qwen4 and 0.552 s for ISTA 32K. We used the 120 ms pause after an invalid answer for this separate block, so do not attribute the timing difference between blocks to the wording alone. These were standalone prompts. A real retry would also cost time for the original failed request.

The current [workstation](../../../ga1a_os/desktop.py) requires Qwen4 for `/play`. The pilot connects to the original gateway, which pauses while ISTA is running. Using the stricter wording up front is a promising first test for an ISTA pilot. Test fresh states and live matches before relying on this result. No human played against ISTA here.

## How we measured it

The question was whether ISTA with thinking off could replace Qwen4 Fast for everyday replies and one-letter game decisions. The targets were comparable answer quality, median first text within 200 ms of Qwen4 and reliable moves. The control was the existing 32K boost72 service with r88. We used the [workstation switch](../../../ga1a_os/ista_session.py) to load ISTA 32K with the repair router, then ISTA 8K. Both use the same IQ2_S weights. See the [aggregate measurements](summary.json).

- Each timing starts on the Jetson with a fresh conversation on a loaded model. First text means the first nonblank visible content. Completion includes the full stream. Times exclude model loading, SSH, screen updates and live previews. Qwen4 can start replying before Enter in the workstation. ISTA waits for submission.
- Qwen4 used the direct terminal gateway. ISTA used its normal transport, including its input count and [specialist selection](../../../ga1a_os/ista_harness.py). Four of the 16 questions triggered extra ISTA guidance. Selection happened before timing. This compares the available workflows.
- We scored the first 12 answers against prepared keys, ignoring case, surrounding whitespace and final periods. The next four are short everyday requests with a manual relevance check. We repeated the first four twice for a timing check, then ran the game prompts. On ISTA 32K we also asked the initial four questions once on Standard. Repetitions do not count as extra quality cases.
- Each model ran in one block. This is a small screening run on a single board. Order, prompt reuse, output length and background work can affect timings. These cases are used. A decision to switch defaults should include fresh multi-turn chat, alternating runs and live gameplay.

## Game replay

We used [Moon Duel’s prompt](../../../ga1a_os/moon_pilot.py), one fresh request per state, thinking off and the first nonempty move after stripping simple formatting. A valid move was a single recognised letter. We separately checked whether it followed the cue and respected the ledge. The rows below use the pilot's five inputs in order. Either of two letters counts where shown.

```text
player  threat  edge  due  impact   accepted
     2       0     0   19      24   J
     1       2     1   24      19   B
     0      -1    -1    9      -1   S
     1      -1     0   55      -1   A/R
     2       2     0   35      14   B/S
     0       0    -1   12      29   J
     2      -1     1   22      -1   B
     1       0     0   51      85   A/R
     2       2    -1   13      17   S
     1       0     1   34      18   J
     0      -1     0   22      -1   B/S
     2      -1     0   51      -1   A/R
```

The initial control stopped after three moves because the previous stream was still clearing. We excluded that incomplete block and restarted with [the game's busy checks](../../../ga1a_os/moon.py). We waited 60 ms between moves, then rechecked busy slots every 80 ms for four checks and every 350 ms thereafter. Move timing includes busy waits and excludes the initial 60 ms pause. The same state stayed fixed during a wait. In the game, the arena keeps moving and the forecast can change. No gameplay code or service defaults changed.

## Chat prompts

1. What's the capital of Canada? Just the city name.
2. If a bus leaves at 09:45 and takes 50 minutes, when does it arrive? HH:MM only.
3. Which is bigger, 9.11 or 9.9? Just the number.
4. Reply with just the last three characters of MX-8037.
5. Which planet is nicknamed the Red Planet? One word.
6. Ava arrives before Max and after Lou. Who arrives first? Name only.
7. How many minutes are in two and a quarter hours? Reply with digits only.
8. Translate 'good night' to Spanish. Only the translation.
9. How many r letters are in strawberry? Answer with a single digit.
10. You have four red balls and six blue ones. Remove two blue balls. How many balls are left? Just the number.
11. What day comes two days after Friday? One word.
12. The label reads 'Port: Hobart. Vessel: Luna. Dock: 12.' Which city? Name only.
13. In one short sentence, what does a Wi-Fi router do?
14. Give me a quick dinner idea using eggs and rice in one sentence.
15. Write a friendly text under 20 words saying I'm running ten minutes late.
16. Briefly explain why the Moon looks bright at night in one sentence.
