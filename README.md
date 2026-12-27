# GA1A OS · Qwen4 on a 16 GB Jetson

**ISTA Qwen4 64K Quick is the default on the reference Jetson.** Run `ga1a` to join the loaded model. Quick and Standard accept up to **64,512 rendered input tokens** including history, instructions and file excerpts. Use `/model ista32` for the original FP16 cache or `/model ista64` to return.

**[Try native ISTA 128K in an isolated benchmark](jetson/ista148/README.md#try-native-128k).** The five-layer configuration passed 23/23 coding regressions and retrieved three codes from 130,027 tokens. A separate 19K workload fell below the memory acceptance floor. Keep 64K Quick for everyday use.

The [64K capacity test](jetson/ista143/README.md) read and answered a 64,481-token request in **5 minutes 23 seconds**. Changing just the ending took **3.88 seconds** in the same slot. Keep the unchanged material first. [Compare coding accuracy and speed](jetson/ista144/README.md) before choosing a profile for repeated repairs. [Batch and cache tests](jetson/ista145/README.md) traced one lost repair to Q8 and found that batch 384 helped longer prompts. [Mixed precision and full FP16](jetson/ista146/README.md) also fit at 64K with more expert layers mapped to the CPU. Both tied Q8 at 18/20 and took longer.

**Next project · [Muse Glimmer 1.5 IQ2_S](glimmer/README.md).** We are preparing a separate coding comparison on the Orin NX. ISTA remains the active model.

**Why ISTA?** In the earlier 32K comparison it solved **8 of 9** multi-file coding projects on the first attempt with Deep thinking. Our original optimised Qwen4 solved **4 of 9**. The original still generates text faster on some tasks. Use `/think deep` for a difficult repair or `/model qwen4` for faster generation and browser access.

GA1A runs Qwen4-35B-A3B locally on a headless **Jetson Orin NX 16 GB**. The Jetson handles inference. Your computer controls which files you share and which changes you save.

[Get started](#get-ga1a-running) · [Compare models](#coding-performance) · [Switch models](#switch-models) · [Work in a folder](#work-in-a-folder) · [Browser and API](#connect-to-a-headless-jetson) · [Benchmarks](RESULTS.md)

## Live typing

**[Real-time inference](ga1a_os/LIVE.md) lets you see a reply before you press Enter.** In Fast mode, pause while typing and the Jetson starts streaming a draft into the terminal’s blue panel. Change “ocean” to “moon” and a new poem takes shape. Press Enter without changing the prompt and GA1A can continue the reply already in progress.

![GA1A OS on a Jetson Orin NX. A typist replaces “ocean” with “moon” in a haiku request. The ocean poem clears and a new poem about the moon streams into the blue panel before Enter.](ga1a_os/live-typing.gif)

## Coding performance

**Choosing an ISTA profile.** Both profiles solved all three new two-file repairs. On 20 short repairs, 32K solved one more. The [matched comparison](jetson/ista144/README.md) used the same 23 requests with no retries. These inputs fit both sizes.

| Profile | Short repairs | Fresh two-file repairs | Total request time | Minimum available RAM |
| --- | ---: | ---: | ---: | ---: |
| `ista64` · Q8, batch 256 | 18/20 | 3/3 | 8 min 53 s | 1,551 MiB |
| `ista32` · FP16, batch 512 | 19/20 | 3/3 | 8 min 15 s | 1,515 MiB |

In a [separate 45,651-token test](jetson/ista144/README.md#larger-input-and-installed-service), 64K repaired two files in 4 minutes 20 seconds and passed all 2,992 checks. The prompt included synthetic conversation history. The 32K input guard rejected it before generation.

### Earlier Qwen4 comparisons

Both optimised models use their own prompts, inference settings and editing workflow. **Model 1** is the original GA1A Qwen4 build with boost72. **Model 2** is the optimised ISTA version of Qwen4. Stock Qwen4 is the unmodified timing baseline. A dash means that configuration was not tested on that workload.

| Test on the same 16 GB Jetson | Stock Qwen4 | Model 1 · Qwen4 | Model 2 · ISTA Qwen4 |
| --- | ---: | ---: | ---: |
| [Long Python generation](jetson/load86/README.md), thinking off | 15.71 tokens/s | **52.63 tokens/s** | — |
| [Three targeted edits](jetson/load86/README.md), generation | 15.99 tokens/s | **58.73 tokens/s** | — |
| [Short Python repairs](quality/ista131/README.md), 2K context | — | 11/20 | **19/20** |
| [Two-file projects](jetson/ista135/README.md#fresh-results), 32K context | — | 3/4 | **4/4** |
| [Eight-file projects](jetson/ista138/README.md), 512 thinking tokens | — | 2/9 | **4/9** |
| Eight-file projects, 4,096 thinking tokens | — | 4/9 | **8/9** |
| Hardest three of those nine, 4,096 thinking tokens | — | 0/3 | **2/3** |

The coding scores count first attempts that passed independent checks on synthetic Python tasks. The nine-project study replayed known projects with the relevant paths supplied. The grader could not verify four Model 1 submissions. The 4,096-token limit per request was a lab setting for Model 1 and corresponds to Deep on ISTA. These results compare complete workflows and give us a reason to prefer ISTA for coding.

### When is ISTA faster or slower?

| Matched workload | Model 1 · Qwen4 | Model 2 · ISTA Qwen4 |
| --- | ---: | ---: |
| [First text on 12 short questions](results/2026-12-19/lab-139/README.md), median before Quick tuning | **405 ms** | 412 ms |
| [Two-file projects](jetson/ista135/README.md#fresh-results), generation | **48.88 tokens/s** | 36.66 tokens/s |
| Average request time per two-file project | **16.65 s** | 19.96 s |
| [Eight-file projects](jetson/ista138/README.md), generation at 4,096 | **37.72 tokens/s** | 32.33 tokens/s |
| Average request time per eight-file project | 111.88 s | **86.63 s** |

ISTA took about three seconds longer on each small project. On the larger replay it finished **25 seconds sooner per project** on average. Its paired-edit workflow asks for both changes in one request. Model 1 made two requests per project.

**Model 1 generated long Python answers 3.35× faster than stock** with the same target weights. Across six requests, total wait fell from 359 to 114 seconds. The [stock comparison](jetson/load86/README.md) used 32K context, identical sampling and no prompt reuse. The long programs passed syntax checks. That test did not assess functional correctness. See [energy and timing results](results/2026-12-16/lab-86/summary.json) for the full breakdown.

## What made the difference

- **Verify several tokens at once.** A [small draft model](jetson/five12/README.md) proposes up to four tokens. Qwen4 checks them together. For edits the runtime can also look up matching sequences in the supplied code. [Custom CUDA kernels](jetson/speed71/README.md) reduce the cost of those checks.
- **Reuse the beginning of a changing prompt.** In a [630-token typing test](jetson/prefix88/README.md), changing the last word reused **606 tokens**. The revised answer took **0.52 s instead of 2.21 s**. Preparing the first checkpoint cost 0.24 s.
- **Start answering while you type.** In [three live drawing requests](jetson/typing89/README.md), reordering the prompt cut median time to first text from **1,463 ms to 100 ms**. In a separate trial, changing “light” to “light blue balloon” and pausing for 750 ms gave the first text in **7 ms** after Enter. The full reply took 9.76 s. Both test modes missed some drawing constraints.
- **Send less source.** The workstation searches locally and offers relevant excerpts for review. In a separate [browser document test](jetson/speed94/README.md), editing three selected passages took **3.61 s instead of 10.27 s** for the whole files. All three final files matched exactly.
- **Keep verified work after an interruption.** An [optional API client](chat/STREAM_SECTIONS.md) kept **200 of 201 streamed lines** after a late change to a JavaScript task. The [revision took 5.51 s instead of 44.63 s](quality/stream92/README.md). This requires structured sections and independent checks. Ordinary chat discards obsolete output.

## Get GA1A running

**Use one setup command on both machines.** The reference board also has the [resident ISTA add-on](ga1a_os/ISTA_RESIDENT.md). A fresh installation starts with boost72 and needs the separately provisioned ISTA weights and libraries for Model 2.

Select **Code → Download ZIP** on **main** and extract it, or clone the repository. Run this from its top folder with Python 3.10+ as your normal user.

```sh
python3 -IB setup_ga1a.py
```

### Run on a dedicated Jetson

**New board?** Start with the [engine and weights](SETUP.md#rebuilding-on-another-jetson). Setup requires a provisioned Orin NX 16 GB with the verified boost72 runtime under `~/qwen4`. The reference board runs JetPack 6.2.2 with NVMe storage. A [minimal Linux image](ga1a_os/IMAGE.md) still needs clean-device testing.

On a provisioned Jetson, setup asks before installing the owner tools and again before starting GA1A. The model stays loaded. If GA1A is already installed, setup checks its health and leaves it running. [Automatic startup](ga1a_os/AUTOSTART.md) and [signed upgrades](ga1a_os/UPDATES.md) are separate choices.

### Install on your computer

With [key-based SSH to `jetson`](SETUP.md#connect-your-computer) working, run the same command on **macOS or Linux**. On **Windows**, run `py -3 -IB setup_ga1a.py`. Setup installs the workstation launcher, checks the connection and prints any PATH step needed. It asks before updating an older launcher and keeps a backup. [Platform details](ga1a_os/PROJECT.md#install-the-workstation-launcher) include the untested native Windows path.

Use `python3 -IB setup_ga1a.py --check` for checks alone. Once installed, run `ga1a doctor` even if chat cannot connect. The workstation features are on **main** and work with the existing signed Jetson 1.13.0 release.

### Try it on a Mac or Linux PC

**Without a Jetson**, install [Magnitude](https://magnitude.dev/), load a model that fits and leave it running. In the extracted GA1A source folder run `python3 -B -m ga1a_os.local`. This [local chat option](ga1a_os/LOCAL.md) uses your computer’s model and speed and supports text chat only. It has been tested with a simulated local API.

## Model selection

Both models run Qwen4-35B-A3B on the same Jetson. The original uses IQ1_M and an IQ4_NL lookup table. [ISTA](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF) uses GSQ-RCO IQ2_S and a BF16 lookup table.

### Switch models

Run `ga1a` on your computer, then type `\model` or `/model` in the GA1A terminal. Choose a number or enter a direct command. **The coding harness switches with the model.** Type `/status` to check the active harness and context size.

| Menu key and configuration | Direct command | When to use it |
| --- | --- | --- |
| **1 · Qwen4 32K** | `/model qwen4` | Keep the original gateway, browser, API and checked previews available. |
| **2 · ISTA 8K** | `/model ista` | Short coding tasks with small inputs. |
| **3 · ISTA 32K** | `/model ista32` | Original FP16 cache, batch 512. Best short-repair result in the matched test. |
| **4 · ISTA 64K (default)** | `/model ista64` | Q8 cache, batch 256. Longer conversations, larger inputs and the resident text API. |

All three ISTA sizes share one conversation. Qwen4 keeps its own history. **On the [resident installation](ga1a_os/ISTA_RESIDENT.md), exiting a normal chat leaves ISTA 64K and its authenticated text API running.** Use `ga1a --qwen4` for a temporary Model 1 session. Switching models needs an idle board, reloads the weights and renews gateway credentials. ISTA 8K and 32K are temporary and pause the API. Older 32K add-ons keep their original default until [upgraded](ga1a_os/ISTA_RESIDENT.md#upgrade-a-resident-installation).

Without the add-on, the [older workstation workflow](ga1a_os/PROJECT.md#model-selection) loads ISTA on demand, pauses the Qwen4 gateway and restores it on exit. If ISTA is unavailable, it tries Qwen4.

When Qwen4 recognises a coding request, the blue panel suggests ISTA once per session. The suggestion stays hidden on ISTA and never changes the active model.

### ISTA thinking modes

| Mode | Command | Thinking tokens | When to use it |
| --- | --- | ---: | --- |
| **Quick** | `/think quick` | 0 for chat | Default. Uses Standard for project work, recognised Python repairs and repair commands. |
| Standard | `/think standard` | 512 | Short reasoning and repairs |
| Deep | `/think deep` | 4,096 | Difficult logic and coordinated edits |
| Ultra | `/think ultra` | 8,192 | 32K and 64K. Coding performance at this budget is unmeasured. |

On [12 fresh short questions](results/2026-12-19/lab-140/README.md), Quick’s new formatting instruction improved exact replies from 6/12 to 12/12. Median time to a complete reply rose from 0.55 to 0.57 seconds.

Use **Ctrl-T** to change one draft or `/think` with a mode name to set the session preference. Larger budgets leave [less room for input](ga1a_os/PROJECT.md#ista-thinking-modes). Check `/status` before sending a long prompt.

On the [nine-project replay](jetson/ista138/README.md), ISTA went from **4/9 at 512** to **8/9 at 4,096**, with average time rising from 39 to 87 seconds. A separate supervised run starting at 2,048 reached 9/9 with two extra correction requests.

For [short Python repairs at 2K](quality/ista131/README.md), ISTA solved **19/20** on the first attempt against Qwen4’s **11/20**. The [tuned 32K repair mode](jetson/ista134/README.md) also scored 19/20 and solved six new tasks. With Standard, a [31,721-token prompt](jetson/ista133/README.md) took 115 seconds on first read and 2.4 seconds when only the ending changed.

Use `/repair` on ISTA 32K or 64K for a pasted Python function. In a trusted folder, try [`/pair first.py second.py TASK`](ga1a_os/PROJECT.md#working-across-files-with-ista) for two edits. Review both diffs and run your checks. If a check fails, use [`/pair-fix`](ga1a_os/PROJECT.md#correct-a-failed-pair) with the input, expected result and actual result for one supervised correction.

## Work in a folder

The starting point is familiar if you use [Claude Code](https://code.claude.com/docs/en/quickstart) or [Codex CLI](https://developers.openai.com/codex/cli/). Open a terminal in the folder you want to work on and run

```sh
ga1a
```

**Check the mode above your reply.** Starting from home gives you **Chat only**. Inside a project, choose **1** to trust that folder on this computer, **2** for this session or **3** for chat only. Enter defaults to chat only. **Project** shows the folder at startup. Trusted folders automatically share selected excerpts with your Jetson and save changes, including in folders trusted before this update. The red **WRITE ENABLED** label shows when automatic saves are active. Type `\write` to toggle automatic saves for this folder. Session-only access starts with sharing and save prompts. No special file is required. [How folder trust works](ga1a_os/PROJECT.md#folder-trust)

**Create a file.** Try “Create an HTML file of a sailboat in this folder” or “Create hello.py that prints hello”. GA1A checks the destination, shows the contents and follows your write setting. You can also use `/save NAME` to [save a completed reply in this folder](ga1a_os/PROJECT.md#create-a-file).

**One prompt handles conversation and files.** Ask “How are you?” or “Write me a poem” and the live reply can start during a pause. Ordinary chat skips project search. On the [reference Mac and Jetson](ga1a_os/PROJECT.md#verification), median time to the first word after Enter was **29 ms** with a 750 ms typing pause, or **349 ms** when sent immediately. Ask “Can you edit the files in this folder?” or use `/files` to list eligible files locally.

Here’s what happened in a [Mac and Jetson test](ga1a_os/PROJECT.md#verification) on a small website.

> I don’t like the color that’s on this web page.

GA1A followed the stylesheet link in `index.html` to `styles/main.css`, then followed its import to `styles/themes/coast.css`. It identified the header, footer and body colors and asked which should change.

> Make the header background deep teal, #006060. Keep the footer as it is.

```diff
-  --masthead-bg: #9b1635;
+  --masthead-bg: #006060;
   --footer-bg: #324053;
```

With automatic saves off, GA1A asks **Save this change to styles/themes/coast.css? [y/N]** Press Enter to decline. Type `y` to save and see the backup path. The workstation checks that the reviewed files still match. It can trace across files and apply one reviewed replacement in an existing file per turn. Use the [worker](#run-a-headless-job) for an approved multi-step plan.

| At the prompt | What it does |
| --- | --- |
| `/` or `/prompts` | See [one-message prompts](ga1a_os/PROJECT.md#one-message-prompts). Try `/code Write a Python palindrome test` or `/math What is 15% of 240?` |
| `/play` | Challenge the active model to [Moon Duel](#moon-duel) in the terminal. Esc returns to chat. |
| `/status`, `/untrust` | Check the mode or forget the active project and switch to chat only |
| `/undo` | Review and restore the last approved project save in this session. Stops if the file has changed. |
| `/remember Check the mobile menu` | Review and save one local note for this folder |
| `/resume`, `/forget` | Check current files against the note with your approval, or delete the note |
| `/doctor` | Check the connection, gateway, hardware and folder access on resident ISTA or Qwen4. |
| `/files`, `/find reset`, `/open AGENTS.md` | List, search or inspect locally |
| `/project` followed by a question | Explicitly ask about this folder |
| `/live fast`, `/live checked`, `/live off` | Start direct replies during pauses, check the task first (Qwen4 only) or wait for Enter |
| **Ctrl-T** | Change thinking for one message. Qwen4 offers Off, Short and Full. See [ISTA modes](#ista-thinking-modes). |
| **Ctrl-G** or **Fn+Ctrl-G** on Mac | Load an editable starter or cycle ideas |
| `/save NAME` | Create a text file in this folder |
| `/save` | Export a complete HTML page from chat to your Desktop |
| `/new`, `/help`, `/exit` | Clear context, see controls or quit |

**Coming back tomorrow?** Save a short reminder with `/remember`. The next time you open that project, GA1A shows the note. Use `/resume` to see what changed and what to do next. [How undo and reminders work](ga1a_os/PROJECT.md#undo-and-reminders)

**Privacy.** Live typing sends unfinished messages to your Jetson. Choose `/live off` before entering sensitive text. For manual review of file contents use session-only access outside Tor mode. Type `v` to inspect the excerpts before sharing. [File limits and backups](ga1a_os/PROJECT.md#boundaries) · [Privacy guide](PRIVACY.md)

## Moon Duel

**How many times can you hit the red astronaut before you lose five lives?** You're the blue astronaut. The same model that helps you code on the Jetson plays the red one.

![Moon Duel in the GA1A terminal. The blue astronaut jumps over a red shot as a low blue shot heads towards Qwen4 on the opposite ledge.](ga1a_os/moon-duel.svg)

On Mac or Linux, run `ga1a` with your Jetson connected. Type `/play`, press Enter, then press **Space** to start. Both astronauts fire automatically.

**Shots at the same height cancel in midair.** Standing fires through the middle, jumping fires high and sliding fires low. Try sliding just before the next volley to sneak a shot under the opponent’s return fire.

Move with **A/D**, jump with **W** and slide with **Space**. Double-tap Space to chain slides, or jump straight out of one. At the ledge, reverse direction. Qwen4 can reconnect its game channel once. If the shared ISTA connection drops, reopen the workstation. Press **R** if prompted to retry. **Esc** brings you back to the same chat. [Controls and how the opponent plays](ga1a_os/LIVE.md#moon-duel)

## Connect to a headless Jetson

| Interface | Where to start |
| --- | --- |
| Terminal | `ga1a` for the current folder, `ga1a .` for the same trust check or `ga1a chat` for chat alone |
| Browser (Model 1) | [Connect over SSH](ga1a_os/HEADLESS.md#connect) to chat, [edit a document](chat/README.md#edit-one-document) or review a project |
| ISTA text API | [Connect over SSH](ga1a_os/ISTA_RESIDENT.md#connect) for streaming chat, token counts and request usage |
| Qwen4 API | Use the authenticated [GA1A endpoint](chat/CLINE.md#connect-from-vs-code) at `/ga1a/v1` or the [raw model](SETUP.md#one-computer-over-ssh) at `/v1` |
| Cline (Model 1) | [Connect the CLI or VS Code](chat/CLINE.md) for editor tools and persistent client tasks. Cline is optional. |

For a single answer without conversation history or file tools, pipe a question into the terminal.

```sh
printf '%s\n' 'How do CSS custom properties work?' | ga1a ask
```

## Run a headless job

The [headless worker](ga1a_worker/README.md) works on a dedicated copy of your project. Submit a reviewed plan, approve individual diffs, run trusted checks and resume after interruption. [Start the queue and submit your first plan](REFERENCE.md#run-a-headless-job).

On [20 synthetic projects](quality/projects39/README.md) with 16 files each, stock Qwen4 and an earlier GA1A build both solved **15/20** with Short thinking. GA1A took **289 seconds instead of 555**. With scripted user answers to clarification questions, GA1A reached **18/20** in 513 seconds. For a complete example, try [Lunar Freight](examples/lunar-freight/README.md), a six-file offline game written by Qwen4 on the Jetson.

## Try a context handoff

For work that outgrows one context window, keep the original request, confirmed rules and verified progress together. [Walk through the example](REFERENCE.md#try-a-context-handoff). In a [scripted test](quality/renew59/README.md), full replay filled the window at step 10. Two reviewed handoffs carried the task through 25 steps.

## Save and resume progress

[Save a private checkpoint](REFERENCE.md#save-and-resume-progress) to continue a supervised task later. Saving a conversation grants no permission to edit a file or run a command.

[Technical reference and benchmarks](REFERENCE.md) · [Results](RESULTS.md) · [Roadmap](ROADMAP.md#harness-priorities) · [Build guide](CODING_RUNBOOK.md) · [Updates](ga1a_os/UPDATES.md) · [License](LICENSE) · [Third-party notices](THIRD_PARTY.md)

## A note from the author

Thanks to **GPT Astra 6.3** for helping me tune Qwen. I asked Claude to take the benchmark but left it out of development. I wasn’t sure how keen it would be to coach the competition. Astra had no such qualms.
