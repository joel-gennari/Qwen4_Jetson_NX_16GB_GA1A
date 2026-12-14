# Round 48 · Design workflows on Qwen4

14 December 2026 · Jetson Orin NX 16 GB · [plan](PLAN.md) · [routing study](../routes48/README.md) · [evidence](../../results/2026-12-14/lab-48)

## Answer quality

**The only strict gain on the 18 constrained requests was formatting.** Direct wrapped the correct two findings in Markdown bold. General review and both specialist variants returned just the requested letters. With that wrapper removed all four methods would pass all 18. These were short tests of supported findings, approved strings and HTML fragments. They cannot establish visual quality.

| First answer | Development /9 | Confirmation /9 | Generated tokens | Request seconds |
| --- | ---: | ---: | ---: | ---: |
| Direct | 9 | 8 | 2,294 | 78.47 |
| General self-check | 9 | 9 | 2,434 | 82.24 |
| Released specialist | 9 | 9 | 2,081 | 84.44 |
| Compact specialist | 9 | 9 | 2,278 | 80.46 |

The [development](../../results/2026-12-14/lab-48/dev.json) and [confirmation](../../results/2026-12-14/lab-48/confirm.json) requests used manual assignment without a slash token. Compact failed to beat the original. At the time of the run, local rules picked 16/18 intended profiles, missing roster and queue. The later literal-output exception also leaves crumb direct. All three tasks passed direct, so the selected branch replay is 18/18. That replay reuses identical inputs. It excludes planner effects.

### Less structured tasks

[Six additional tasks](OPEN.md) tested actual writing, critique, CSS and HTML. One model reviewer saw shuffled answers without arm labels. The [review](../../results/2026-12-14/lab-48/open.json) awarded one point per satisfied requirement in the order listed in [the fixtures](open_tasks.py). Each task has four requirements. Full passes and individual requirements tell different stories.

| Mode | All four /6 | Requirements /24 |
| --- | ---: | ---: |
| Direct | 2 | 18 |
| General self-check | 5 | 21 |
| Released specialist | 3 | 19 |

All three methods mishandled a strict width boundary or overflow in a container query. The general check met two copy constraints the specialist missed. This is a small exploratory model assessment of static text. No model output was executed or rendered.

### Live paths

The [delivery run](../../results/2026-12-14/lab-48/paths.json) used the actual helpers on the board, Check task, default thinking budgets and synthetic requests. No private project or editor tool ran. All three Cline-format task commands, all three system defaults and the plain bypass delivered the intended prompt and correct answer. Browser automatic critique and copy passed. Automatic frontend stopped during planning. The additional known payment request missed the wording route but returned the right answer. That is 9/11 correct deliveries through to an answer. An unanswered request is a planning failure, even though the static grader has no text to parse.

The [second run](../../results/2026-12-14/lab-48/recheck.json) verified the payment fix with and without an explicit command. The automatic button request again asked which ID the results region had, despite the request supplying it. The manual command worked. The planner sees the original task before any specialist guidance. A command can therefore change the clarification even when the ultimate workflow is identical.

### Prompt selection

[50 previously used routing prompts](../../results/2026-12-14/lab-48/selector.json) compared revision 61308d7 with Qwen4 choosing a domain. Rules matched 34. Qwen4 chose correctly 45 times in one order and 47 in reverse, changing three choices. All 30 unambiguous specialist requests landed in the right domain in both orders. Mixed intents caused most errors. One reversed choice hit the 12-token cap. Consulting the model on general predictions and requiring agreement reached 47, but activated specialists on three out-of-scope requests versus one for the rules. This is a replay of decisions. Only the explicit and local matching paths ship.

On [36 fresh tasks](../../results/2026-12-14/lab-48/modelcheck.json), local rules matched 18 labels, normal order 28 and reverse 32. Each menu correctly routed all 18 clear specialist requests. Local rules caught just one. Four decisions changed when the menu was reversed. Waiting for agreement after a local abstention still triggered four unnecessary specialists against one for the rules.

The [revised prompt](domain.py) asks what must be delivered and leaves mixed tasks general. It fixed all four known mistakes on replay. On [30 further requests](../../results/2026-12-14/lab-48/domain.json), the selector matched 28 labels against 18 locally. **All 15 specialist requests and all eight unrelated requests were correct.** Among seven mixed or unclear requests, it sent an unclear reset request to critique and hit the 12-token cap once. The local rules also had one false activation. These cold, greedy, thinking-off classifications took 38.81 seconds across 30 requests. Routing labels say nothing about the quality of a subsequent answer. Each bank was deliberately challenging and is now used.

### What changed in the client

The [local revisions](../routes48/README.md) and [explicit editor defaults](../../chat/CLINE.md#how-decisions-work) ship alongside the per-request commands. A leading task command takes priority. The default is an exact command alone on the first nonblank line of the initial system message. Free-form instructions retain their original role. Quoted examples in system prose and tool output cannot silently switch the profile.

A [planner diagnostic](../../results/2026-12-14/lab-48/planner.json) tested a command prefix on six new decisions. Both variants asked all three necessary questions and proceeded on all three clear tasks. Review confirmed the questions addressed the right conflict. Only the old button case improved. Keep Check task unchanged. The slash command remains a useful workaround for that case.

### Which guidance to keep

We tried one domain-specific final check plus the general review on each profile. The [fresh comparison](../../results/2026-12-14/lab-48/fresh.json) preceded the [development replay](../../results/2026-12-14/lab-48/replay.json). Each cell gives satisfied criteria across two tasks, with four checks per answer. The model reviewer saw shuffled text. These are static assessments without a second independent reviewer.

| Workflow | Development original → revised /8 | Fresh original → revised /8 | Decision |
| --- | ---: | ---: | --- |
| Critique | 8 → 8 | 6 → 8 | Keep original. The revision noticed hidden selections but assumed irreversibility without evidence. |
| Wording | 6 → 6 | 8 → 8 | Keep original. One length constraint regressed. |
| Frontend | 5 → 6 | 6 → 8 | Keep final checks on states, boundaries, box sizing, references and output. |

Across the three candidates, full passes rose from 3/6 to 4/6 on replay and from 3/6 to 6/6 on fresh work. **Only frontend met the [transfer rule](TRANSFER.md).** It fixed a sizing issue on replay and avoided extra prose on two fresh responses. The remaining boundary error matters. The actual updated frontend prompt also retained [6/6 constrained solves](../../results/2026-12-14/lab-48/frontend.json). No claim about appearance or broader model intelligence follows from this screen.

### Can better selection improve answers?

On [12 further short tasks](OUTCOMES.md) the strict menu and its reverse [each chose all 12 routes correctly](../../results/2026-12-14/lab-48/decide.json). Each policy got 3,072 generated tokens in total with 12 reserved for model selection where used. The reference assignment came from the task author before inference. [Results](../../results/2026-12-14/lab-48/solve.json) include both requests for model selection plus solving, with identical solver calls reused across policies. No clarification or code execution. System defaults and slash commands were absent.

| Policy | Routes /12 | Exact answers /12 | General /3 | Input tokens | Generated tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct | 3 | 6 | 1 | 1,011 | 3,394 | 96.10 |
| Local | 8 | 6 | 1 | 2,295 | 2,579 | 77.44 |
| Reference | 12 | 7 | 1 | 3,264 | 2,568 | 80.72 |
| Qwen4 | 12 | 7 | 1 | 5,919 | 2,592 | 98.11 |
| Reversed | 12 | 7 | 1 | 5,919 | 2,592 | 98.12 |

**The one extra pass masks a real loss.** Critique removed extra formatting on calendar and notice. Frontend dropped part of the button text on chip. Other misses were unwanted text or fences on ledger, mask and grid, plus missing required spaces around the CSS addition operator on offset. All methods failed offset. No answer hit its cap. Ignoring wrappers and extra commentary, direct had the requested value on 11/12 and the other four policies on 10/12. This secondary inspection cannot replace strict grading. The extra exact pass merits further testing. It does not justify enabling the model chooser. The [literal snippet follow-up](LITERAL.md) isolates the frontend loss.

### Exact HTML and CSS snippets

The [extra instruction](literal.py) asked for literal preservation after decoding, required CSS whitespace and no Markdown. The [nine matched cases](../../results/2026-12-14/lab-48/literal.json) used the same Short and output budgets as before. No cutoffs.

| Exact matches | Direct | Frontend | Frontend with literal check |
| --- | ---: | ---: | ---: |
| Three replays | 1 | 0 | 2 |
| Six fresh snippets | 1 | 2 | 5 |

The extra check repaired the replayed CSS and improved fresh results, largely by dropping fences. It still deleted part of the requested button text. That violated the [no-loss rule](LITERAL.md). Keep the proposed instruction out of the client and fall back to ordinary answers for recognized exact entity-encoding or CSS declaration requests. This prioritizes preserving content despite fewer exact passes on the fresh set. A user can still force frontend. The [offline test](test_followup.py) verifies the fallback and override on all nine. Normal layout work retains the earlier frontend change. Use a fresh study to test a safer literal check.

### Run checks

Across [19 guarded batches](../../results/2026-12-14/lab-48/guards.json) there were 493 Jetson calls, including planners, classifications and controls. Seven reached output limits. Two browser tasks paused for clarification. Guard peak was 50.437 °C and minimum available memory was 2,025 MiB. All batches exited normally on the same boost service. The slot was idle at the end. The measurements concern the client helpers in this checkout. Existing sessions were left alone.

## Reproducing the checks

From the root, run these offline checks. They need no model, private projects or browser credentials.

```sh
for suite in chat quality/routes48 quality/design48 quality/quiz48
do
  python3 -B -m unittest discover -s "$suite" -p 'test_*.py' || exit 1
done
```

For the live protocol see the [plan](PLAN.md), [delivery](PATHS.md), [planner](PLANNER.md), [selection](MODELCHECK.md), [follow-up](DOMAIN.md) and [answer comparison](OUTCOMES.md). Use the repository's idle boost checks and the guarded [client runner](../decomp45/run). Example local staging commands for a new, private directory follow. These construct synthetic inputs only. Do not send the graders, task sources or reference outputs to the model.

```sh
work=$(mktemp -d)
python3 -B -m quality.design48.bench prepare dev "$work/dev"
python3 -B -m quality.design48.bench prepare confirm "$work/confirm"
python3 -B -m quality.design48.domain prepare "$work/domain"
python3 -B -m quality.design48.outcomes prepare "$work/decide"
```

After each guarded run return its private files to its own staging directory. Use `report` in place of `prepare` locally. Only after the decisions finish, use `python3 -B -m quality.design48.solve prepare "$work/solve" "$work/decide"`. Keep raw answers outside Git. Each recorded measurement includes a visible-answer hash. No hidden reasoning is collected. For the initial live paths use revision 61308d7 of the chat helpers and for the recheck use 108fa26. The [early manifest](../../results/2026-12-14/lab-48/extra.sha256) pins the latter version of the specialist prompts. The frontend manifest pins 7a059fd. Use that revision of the chat helpers for the model-selection and frontend replays above. The later literal-output exception changes automatic selection. These tests are now development data.

## Paired challenges

The [Opus 5 search](../quiz48/README.md) stopped at its first confirmed miss. Qwen4 received the same individual questions without feedback, tools, specialist instructions or access to references. The comparison used greedy cold coding requests on boost. Short allowed 512 thinking tokens and long allowed 2,048 within the same 3,072 total. The Claude project used a different runtime, Medium effort and a short no-tools setup. Budgets are not directly comparable.

| Unassisted task | Opus 5 Medium | GA1A Short | GA1A longer control |
| --- | --- | --- | --- |
| [Lamp sets](../../results/2026-12-14/lab-48/quiz.json) | Correct | Wrong value and format | Wrong value and format |
| [Minimum fare](../../results/2026-12-14/lab-48/tour.json) | Correct | Wrong value and format | Wrong value and format |
| [Doors](../../results/2026-12-14/lab-48/extra.json) | Correct | Output limit | Unrun |
| [Letter positions](../../results/2026-12-14/lab-48/extra.json) | Correct | Wrong sequence | Unrun |
| [Run lengths](../../results/2026-12-14/lab-48/extra.json) | Three of seven lengths wrong | Eight runs instead of seven | Ten runs instead of seven |

Correcting the wrappers would not change any of the first two grades. The only verified Opus miss also defeated GA1A. Keep these tasks out of general capability estimates.

A separate [position-marker test](MARKERS.md) placed indices at the start of fixed ten-character blocks, without identifying run boundaries. The [marked replay and all three fresh marked answers](../../results/2026-12-14/lab-48/markers.json) hit 3,072 tokens. All three fresh raw answers finished, but none passed. No evidence for adding this transformation. For reliable counts in an application, use a trusted deterministic counter and compare its output separately from unaided model performance.
