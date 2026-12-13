# Round 47 · Adaptive routing · checkpoint 14 December 2026

**Keep routing experimental.** On the [32-task development replay](../../results/2026-12-14/lab-47/pilot.json), asking Qwen4 to anticipate the main error selected 22 solves versus 20 for planning and 18 for direct. An open request to choose gave 20 and selected planning 31 times. The error-focused selector won that screen. It failed the [fresh comparison](PLAN.md).

| First answer | Code /16 | Reasoning /8 | Total /24 |
| --- | ---: | ---: | ---: |
| Direct, 1,024 thinking | 12 | 1 | 13 |
| Plan then implement, 512 each | 7 | 1 | 8 |
| Direct, 1,280 | 12 | 2 | 14 |
| Qwen4 chooses direct or plan | 7 | 1 | 8 |
| Same menu reversed | 9 | 1 | 10 |
| Qwen4 writes a strategy | 8 | 0 | 8 |
| [Disagreement fallback](ORDER.md) | 7 | 1 | 8 |
| Opus 5 Medium in Claude Project | 16 | 8 | 24 |

We recorded [choices](../../results/2026-12-14/lab-47/choices.json) before solver calls, then counted the selected branch including its decision cost. All primary choices parsed. Only one of seven decisive coding choices was correct. Seven flipped with menu order. The selector picked planning on all general questions. [Grades](../../results/2026-12-14/lab-47/first-summary.json) use exact formats, including bare digits for general answers. Markdown bold around correct numbers costs credit. Code must pass 64 checks per task, including the restricted grader. Two first answers used unsupported exception handling. The small [Claude comparison](COMPARISON.md) used project threads with a coordinator and uncontrolled web budgets. No GA1A-only wins here. No general intelligence inference.

## Reuse

From repository root, export a clean question pack to a new directory or replay the completed first-pass summary.

```sh
python3 -B -m quality.adaptive47.questions ../GA1A-questions
python3 -B -m quality.adaptive47.first
python3 -B -m unittest discover -s quality/adaptive47
```

The opt-in lab CLI reads a single Python task and signature. Use an idle 32K server and the Round 45 tunnel. It prints untested code. Transport failures abort. A malformed completed choice defaults to PLAN. No chat changes.

```sh
python3 -B -m quality.adaptive47.solve risk < task.txt
```

## Paused at the owner's request

The original 24 first answers are complete. The supervised example screen scheduled 25 corrections. Nine requests finished before cancellation. The retry guard exited 130 by request. No correction score is included. Keep the partial evidence separate. Resume with a fresh monitored retry bundle built from the saved screens and original answers, then inspect every answer before restricted grading. Never pass an interrupted bundle through as complete. Use the [device procedure](../../AGENTS.md#run-jetson-experiments-safely). The report module expects completed retry grades. The first module above needs none.

[Six harder questions and calculation method choice](EXTENSION.md) are prepared and unrun. Use extension.py and calculation.py with fresh private bundle paths. Collect the hard choices before the hard solvers. Preserve all prior scores. No normal chat execution, model training or deployment.
