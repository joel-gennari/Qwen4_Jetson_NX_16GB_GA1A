# Round 79 · Arcfall on the headless worker

**16 December 2026.** [Play the reviewed game](../../examples/arcfall/README.md) locally. This was a supervised development trial on one original, single-player browser arena. The worker had approved access to a disposable scaffold on the Jetson. It received a goal, rules and a specific task for each file. The operator supplied the map layout, file boundaries and interfaces. No browser, Cline, external model or service change was required for the worker runs.

## Could Qwen4 choose its own paired reads?

The [predeclared test](PLAN.md) compared a separate suggestion with the operator's direct prerequisites. Before each edit with earlier files available, Qwen4 saw the step and a catalogue of filenames. It could suggest zero, one or two IDs. The worker still received the reviewed inputs together. One step had an empty catalogue and needed no suggestion. The eight calls took 47.26 seconds in total.

| Task | Reviewed supporting files | Suggested |
| --- | --- | --- |
| Round rules | None | Level |
| Ray traversal | Level | Level |
| Movement | Level and rules | Both |
| Target selection | Ray and rules | Level and ray |
| Sentry logic | Level and rules | Level and motion |
| Pulse | Target and rules | Both |
| Keyboard and mouse | None | None |
| Page | None | None |

The exact set matched **5/8**, including **2/4 pairs**. Different selections could still be useful. This measures agreement with the plan, without comparing downstream code quality. Keep suggestions advisory. When prerequisites are known, [group the verified outputs](../../ga1a_worker/README.md#group-dependency-reads) directly. This saved a separate discovery turn in the repair job. The Cline permission model is unchanged.

## What the worker delivered

| [Guarded measurements](../../results/2026-12-16/lab-79/summary.json) | First job | Repair job |
| --- | ---: | ---: |
| Steps completed | 9 | 5 |
| File generations | 9 | 4 |
| Generated tokens | 5,698 | 2,823 |
| Generation seconds | 119.79 | 58.85 |
| Generation tokens/s | 47.57 | 47.97 |
| Elapsed seconds, including selection | 193.84 | 72.62 |

Both used the same 32K boost72 service, 512 thinking tokens within 3,072 and a new worker CLI process per dispatch. Rates divide file-generation tokens by generation time. They exclude selection calls. Elapsed time excludes operator review, hand coding and testing. The jobs differ in size and content. Peak temperature was 50.25 °C and minimum available memory was 2,205 MiB. Both guards exited successfully. The original service, profile and libraries were checked afterwards.

All nine files passed their original substring checks. Four needed repair. A filename at the start of the level module and Markdown around the input module prevented clean delivery. The input handlers also changed private variables instead of the returned state. Negative ray components yielded negative distances. The movement function compared unit inputs with maximum speed and omitted the speed multiplier.

After review, the [second job](followup.py) received those failures, grouped declared dependencies and checked source delivery before applying edits. It repaired all four files and reused the unchanged rules file by hash. The new delivery checks catch a leading filename or code fence. They cannot establish valid JavaScript or correct physics.

The supervising assistant wrote the renderer, styles, sound, gameplay loop, radar, control integration and tests. It extended chase behaviour with routing, changed the starting position and added the offline content policy. The browser test caught a spawn inside a wall during integration. That spawn was moved and the runtime now excludes blocked positions. This project does not demonstrate unattended game creation or long-context exhaustion.

## Recheck

Run these from the repository root with Python 3, Node, Playwright and Chrome available. The browser check only opens the reviewed example with external requests blocked. Never point it at a worker queue or unreviewed source.

```sh
python3 -B -m unittest discover -s ga1a_worker
python3 -B -m unittest discover -s quality/arena79
node quality/arena79/check.cjs
```

The [browser fixture](check.cjs) checked 5,705 ray crossings, all 12 spawn routes, axis and diagonal movement, occlusion, cooldown, pause, blur, a complete loss, a win by aiming at visible targets, restarts, pointer input and emulated touch. The standalone file also passed. Tests used synthetic inputs. No generated scene or timing answer ran on the Jetson.

The [first bundle](bundle.py) and [repair bundle](repair.py) are for supervised replays only. Follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) with a new owner-only directory for each. The [client](client.py) uses scoped replacement permission on the new scaffold. Keep raw files outside Git. The [report](report.py) accepts private directories named `first` and `fix` with exit, guard and counter files. Treat this task as used.
