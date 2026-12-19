# Work from your project folder

Open a terminal **on your computer** in a project you trust. With the [workstation launcher](#install-the-workstation-launcher) installed, run

```sh
ga1a
```

## Create a file

Start in a folder with project access. Try “Create an HTML file of a sailboat”
or “Write a Python file named tides.py that converts feet to metres”.
The workstation suggests a filename when you omit one. It displays the full
destination and checks folder access before requesting the file. Only the
request and generation instructions go to the model. When automatic saves are off, review the contents
and type `y` to create the file. Enter declines. Use `/save other.html` to
review the same proposal under a different name.

- `/save NAME` also works on a completed chat reply. Use a single code block
  or plain text. HTML requires one complete page. A new conversation or
  model switch clears the reply. Bare `/save` still exports a complete page
  to the Desktop.
- The destination is always the launch folder. Choose one supported text
  filename without directories. Ignored files, links and existing names are
  refused. Each approved creation is checked on disk. It has no previous
  version for `/undo`. Ask for an edit to change an existing file.
- ISTA Quick uses Standard thinking for creation. ISTA reserves 8,192 output
  tokens at 32K or 64K, or 3,072 at 8K in addition to the thinking budget. Large
  requests can take several minutes. Original Qwen4 reserves 8,192 output
  tokens through the owner's local 32K model endpoint for this one request.
  The SSH helper checks the active port, idle slot and rendered input size. A cut-off stream cannot be saved.

## Tor project mode

With folder access enabled, type `/tor` to use the checkout's local
`TOR.md` guide. Type a request next or enter `/tor TASK` in one line.
This mode routes ordinary questions through reviewed project work until
`/tor off`, `/new` or revocation. The guide starts with `# Tor`, fits in
4000 bytes and can contain lines like `- topic, synonym: src/example.cpp`.
An explicit relative file path takes priority. The workstation selects
matching files locally. On submission it lists and automatically shares
selected excerpts, recent project history and follow-up reads with the
Jetson over SSH. Paired edits also share their selected inputs automatically.
The write setting stays unchanged. Use `/tor off` to return to normal
folder sharing. No project scripts are executed.
The guide is read-only in this mode.

Run `ga1a ready` in a shell to check resident ISTA with a 1.2-second
SSH budget. Exit zero means ready at probe time. A request can still find
the slot busy. No folder contents or model prompt are sent.

## Model selection

**ISTA 64K Quick is the default.** On the [resident Jetson](ISTA_RESIDENT.md), `ga1a` joins the loaded model and `ga1a ask` uses its text API. Five of six earlier 32K [warm launches](../results/2026-12-19/lab-141/README.md) reached the prompt in under a second. Type `\model` or `/model` to choose a configuration. Press Enter to keep your selection. Use `ga1a --qwen4` for the original Qwen4 model and browser.

| Choice | Best use | Limits |
| --- | --- | --- |
| **1** · `/model qwen4` | Faster replies and larger projects on the original IQ1_M boost72 build | 32K context. Live typing, browser and editor API available. |
| **2** · `/model ista` | Short coding repairs on the optimised IQ2_S build | 8K context. Up to 7,168 input tokens on Standard. |
| **3** · `/model ista32` | Original FP16 cache, batch 512 | 32K context. Up to 31,744 input tokens on Standard. |
| **4** · `/model ista64` | **Default** on the updated resident installation, Q8 cache, batch 256 | 64K context. Up to 64,512 input tokens on Standard. |

The model selector also switches the harness after the Jetson confirms the change. Check the **Harness** line in `/status`. The [original Qwen4 harness](harness.py) keeps its live and single-edit behavior. The [ISTA harness](ista_harness.py) controls its own prompts and two-file repairs. Both use the workstation’s existing folder permissions, local diffs and backup storage.

On Qwen4 the blue panel suggests `\model` and option **4** on the upgraded board when you start coding. The workstation checks your typed request locally. The suggestion stays out of the model prompt and disappears when you change the draft to a different topic. It stops after the first submitted coding request or a switch to ISTA. All ISTA profiles suppress it.

### ISTA thinking modes

ISTA starts on **Quick**. This gives ordinary chat a direct answer. Project requests, recognised Python function repairs, `/pair`, `/pair-fix` and `/repair` retain the Standard budget. Quick adds a brief format reminder for short answers. For unambiguous requests to copy the first or last characters of an ASCII identifier, it supplies a locally checked slice as evidence. Set the mode for this session or press **Ctrl-T** to cycle modes for one draft. Check `/status` for the active limits.

| Command | Thinking limit | Total reply space including thinking | 8K input limit | 32K input limit | 64K input limit |
| --- | ---: | ---: | ---: | ---: | ---: |
| `/think quick` | 0 for chat | 1,024 | 7,168 | 31,744 | 64,512 |
| `/think standard` | 512 | 1,024 | 7,168 | 31,744 | 64,512 |
| `/think deep` | 4,096 | 5,120 | 3,072 | 27,648 | 60,416 |
| `/think ultra` | 8,192 | 9,216 | Unavailable | 23,552 | 56,320 |

Deep is the best tested setting for hard paired edits. **Ultra has not been benchmarked** and may take several minutes. Use `/model ista32` or `/model ista64` before choosing it. Switching from Ultra to 8K resets thinking to Standard. All sizes otherwise share the same thinking preference and chat. Qwen4 keeps its own settings.

The input includes instructions, history and supplied files. On 64K, a plain chat message or piped `ga1a ask` question can contain up to 256 KiB of UTF-8 text. The rendered token limit still applies. Project selection remains limited to six files and 20,000 bytes. Send on Enter. If the input exceeds the limit, choose Standard, switch to a larger profile or clear the chat with `/new`. The earlier `/think short` command still selects Standard. Use `/think off` to explicitly disable thinking, including for project work. In Off, paired edits, corrections and `/repair` require switching to Quick or a thinking mode first.

The [64K profile](../jetson/ista144/README.md) uses Q8_0 keys, values and index keys. The [32K profile](../jetson/ista132/README.md) keeps full cache precision by mapping three layers’ expert weights to CPU memory. Placement can change answers. With the [optional long prompt router](../jetson/ista133/README.md), `/status` shows **Exact prefix reuse**. Keep large, unchanged blocks at the beginning and ask new questions at the end. The complete prompt still counts toward the limit. Changes near the start can cost a full read.

Reuse requires two consecutive requests over 2,048 rendered tokens in the same chat, single-file project or paired project mode. A model change, resize, `/new` or interrupted generation means a fresh read. No checkpoint is saved to disk. For large edits, both long profiles place approved file excerpts ahead of recent conversation so an added reply can leave more of the prompt unchanged. Session-only access prompts before sharing outside Tor mode.

**Pasted Python repairs.** On the prepared device, choose `/model ista64` or `/model ista32` and `/think standard`. Check for `/repair` in `/status`. Type `/repair` followed by a space and paste the requirements, function definition, caller and a checked example together. The command runs one standalone request. It reads no project files, makes no edits and leaves chat history unchanged. The 2,048-token limit for this command includes guidance and formatting. Use normal chat for larger inputs.

For ordinary first-turn chat, the same tuning applies automatically when the function specialist recognizes a Python signature, thinking is enabled and the rendered input fits 2,048 tokens. Follow-ups, explicit `/code` or `/plain` prompts and single-file edits keep their existing behavior. The [repair trial](../jetson/ista134/README.md) improved the earlier 32K result from **15/20 to 19/20** with no lost solves. On six new tasks, the tuned profile passed six and the earlier profile passed five.

### Working across files with ISTA

Start in **Project** mode with `/model ista64` and `/think deep`. Check for `/pair` in `/status`. For example, to repair two modules in one response, type

```text
/pair src/parse.py src/fees.py Apply docs/rules.md and preserve the behavior of src/service.py. A batch with no rows must cost zero.
```

You can also start with `Fix src/parse.py and src/fees.py together.` and include the same instructions. With automatic writes enabled the ISTA harness applies the requested pair directly. In manual mode outside Tor it offers the pair first. Switching models selects the harness automatically.

Name exactly two existing Python targets by relative path, then describe the contract and name the caller or supporting documents. Use forward slashes and target paths without spaces. ISTA receives up to six complete files totaling 20,000 bytes, including root `AGENTS.md` when present. When prompted, check all suggested paths and use `v` to review the text before sending. If it is too large, select fewer supporting files or ask for one file per turn. An explicit `/plain` or `/code` keeps the single-file workflow.

ISTA must return two unique literal edits in order. With automatic saves off, review both diffs separately. Declining either leaves both originals in place. The launcher rechecks the inputs and saves one file at a time. If the second write fails it tries to restore the first from its verified backup. A conflicting edit stops restoration. Inspect both files after an interruption. Run the project's own checks after saving. GA1A does not run the proposed code. Use `/undo` twice to review the two reversals in reverse order.

See the [larger package study](../jetson/ista136/README.md) for results and limitations. Qwen4 retains its usual one-file approach. In the [earlier trial](../jetson/ista135/README.md), Qwen4 handled individual edits more reliably than ISTA.

#### Correct a failed pair

ISTA checks that both Python files compile locally before saving. It never runs project code. This checks syntax against the workstation Python version. It cannot establish correct behavior. If the edit format or syntax fails, type `r` to request one new pair from the original sources. Enter discards the proposal.

When a behavior check fails, give ISTA one concrete input and both the expected and observed results. Remove secrets from the diagnostic and keep it within 1,024 bytes.

- **During review**, type `f` at either save question and enter the failing case. Check the proposed edits and diagnostic before sending again. Both save decisions start over.
- **After saving**, run your own tests. If a test fails, report it in the same session. For example, type `/pair-fix process([[11,4],[12,3],[13,2],[14,1]], 5) expected 2, observed 3.` Review the original inputs, prior proposal and failure before sending. ISTA can correct one of the two files. The new diff is against the version on disk. Saving the correction gives `/undo` to that last change. Keep the original pair backup paths.

Each pair allows one correction request. A failed request consumes the attempt. A new project turn, model change, `/new`, undo or exit clears the correction context. A change to either file or any shared supporting file stops a retry. After a correction, rerun the failing check and the wider suite yourself. The [independent caller tests](../quality/ista137/README.md) run only on reviewed synthetic projects.

### Performance and setup

On [nine synthetic Python projects at 32K](../jetson/ista138/README.md), ISTA with Deep passed 8/9 on the first attempt. Original Qwen4 with the same per-request thinking allowance passed 4/9. ISTA generated 32.33 tokens/s against 37.72 for Qwen4. Its single paired request averaged 86.63 seconds per project against 111.88 seconds across Qwen4’s two requests. These were replays with the target files specified.

In the original 2K trials with identical specialist guidance and 512 thinking tokens, ISTA solved [19 of 20 synthetic Python repairs](../quality/ista131/README.md) on its first try. Qwen4 solved 11. With direct prompts and thinking off the scores were 12 and 11. These early results cover short functions with a caller and an example. On a separate long-code timing workload at 2K, [ISTA averaged 45.94](../jetson/ista130/README.md) generation tokens/s and [Qwen4 averaged 51.53](../jetson/ista96/README.md). The menu does not change the weights or default settings of the owner service.

ISTA uses specialist guidance when the request matches. Use `/plain` for one question without that guidance. Switching clears project context and the last page available to `/save`. Folder permissions, sharing and write settings still apply.

**On the resident installation**, closing a normal session leaves ISTA 64K ready. Close other sessions before switching. Temporary Qwen4, ISTA 8K and ISTA 32K sessions reload ISTA 64K on exit. Switching renews access details. Only Qwen4 offers browser access and checked preview. Both models support [live typing and Moon Duel](LIVE.md). See [owner recovery](ISTA_RESIDENT.md#switching-and-recovery) if a switch is interrupted.

Older 32K resident installations and on-demand installations keep their 32K default. **Without the resident add-on**, the workstation checks the weights before pausing the original gateway. ISTA has exclusive use until you switch back or exit. This took [33.6 seconds to load](../results/2026-12-19/lab-140/README.md) in one test. If the installation is missing or busy, the launcher tries to stay on Qwen4. The browser and API return with fresh credentials when Qwen4 is restored.

**Provisioning.** The workstation launcher needs the [awake reference installation](AUTOSTART.md) with the r88 router, [ISTA shards](../jetson/ista96/README.md) in `~/qwen4/ista96`, [Round 129 CUDA](../jetson/ista129/README.md) in `ista129/full` and [Round 130 engine](../jetson/ista130/README.md) in `ista130/full` below that runtime. The [session code](ista_session.py) checks the core pins before pausing the gateway. When loading 32K it prefers the verified `ista134/candidate/libllama-server-impl.so` for repair tuning and long prompts. If absent it checks `ista133/candidate/libllama-server-impl.so` for long prompts alone. Missing both gives **Full replay** on the original 32K settings. A changed or linked router fails verification. Setup does not download weights or build these optional libraries. The selector is available in the workstation launcher only. The [resident owner](ISTA_RESIDENT.md) requires the verified Round 134 router and provides a separate authenticated text API.

## Folder trust

The terminal shows **Chat only** or **Project** at startup and in the prompt. Check the **Folder** line before working with files. Use `/status` to see your access again. The first time you open a project, GA1A shows its full path and asks for a choice.

| Choice | What happens |
| --- | --- |
| **1** Trust this folder on this computer | Remember this folder. Automatically share relevant excerpts and save changes. |
| **2** Allow for this session | Ask before sharing excerpts and saving changes. |
| **3** Chat only, or press Enter | Keep project access off. Start again to choose differently. |

**WRITE ENABLED** appears in red above the preview when GA1A can create files, apply valid single or paired edits and perform a requested `/undo` without another prompt. This includes previously trusted folders. Type `\write` to toggle, or use `/write on` and `/write off`. Off restores save prompts and leaves sharing unchanged. A trusted folder remembers the setting across restarts. Session-only changes expire on exit. Diffs, backup and stale-file checks still apply.

“Can you see index.html?” checks readability locally. It sends no file contents and selects the file for follow-ups.

An empty folder works. No Git repository, `index.md` or `AGENTS.md` is required. The launcher never climbs to a parent repository. Project search includes eligible subfolders, but launching from a subfolder asks separately. Home, its parents, drive roots, dot folders and the top level of Desktop, Documents and Downloads stay in chat only, even with `ga1a .` or `ga1a project`. Open a specific project beneath Desktop instead.

Use `ga1a chat` to skip project access even in a remembered folder. From **Project**, `/untrust` forgets that launch folder and switches to **Chat only**. Other sessions using the same saved permission check it again on their next file action. A separate session-only grant expires independently. This does not undo saves, erase backups or retract text already shared. Explicit `/save` can still export an HTML page to your Desktop in either mode.

## One-message prompts

Type `/` to browse, or `/prompts` to print the list. Start the message with a name and a space. In the colour terminal editor the name turns yellow and your question keeps its usual colour. The choice lasts one turn. Thinking is independent.

| Example | Guidance |
| --- | --- |
| `/code Write a Python function that doubles n.` | Coding and algorithms. `/code` and `/coding` use `/algorithm`. |
| `/math What is 15% of 240?` | Equations, units and checks. `/maths` also works. |
| `/exact-text Extract every third letter of ABCDEF.` | Literal text and indexing |
| `/constraints Write a six-word mystery.` | Output requirements |
| `/frontend Build a booking form.` | Frontend design |
| `/design-critique Review this layout.` | Usability and accessibility |
| `/ux-writing Shorten the label “Send a new request”.` | Interface copy |
| `/plain Describe the moon.` | Skip specialist guidance |

The workstation uses the [existing specialist profiles](../chat/specialists.py). Guidance costs context and adds no separate routing call. Live preview and Enter use the same instructions. A request such as `/code Update index.html` follows the usual file review process. A prefix grants no permission to share, save or run anything. These shortcuts require the current workstation launcher. The signed 1.13.0 Jetson owner terminal is unchanged.

## Ask in plain language

- “Update the current AGENTS.md to say we run staging checks on Monday.”
- “Change the heading in the main HTML file to Welcome aboard.”
- “Why does the reset button disappear on the account page?” Then “Fix the rule in src/styles/forms.css.”

1. **Ask.** Press Enter on a file question. GA1A looks for names, symbols and related text locally. It can follow two levels of common web imports. It offers root `AGENTS.md` as guidance when available.
2. **Share.** Trusted folders and Tor mode list the selected paths and share them automatically. Otherwise check the suggested relative paths and line ranges. Type `v` to inspect the text and recent conversation. Type `y` to send or press Enter to cancel. If the Jetson requests a further read or search, review the combined selection again. For a question with no selected text or history, Enter sends the question directly.
3. **Review.** For a change, start with an edit verb such as “Update” or “Fix”. Check the proposed diff. When prompted at **Save this change to …? [y/N]**, type `y` to save or press Enter to discard. A successful save prints the file and its backup path. If a shared file has changed, ask again with the latest version.

Use `/files` to list eligible files. The launcher uses the wording of your request to choose between conversation and project work. If it misses your intent, use `/project` followed by the request. Use `/find reset` or `/open src/styles/forms.css` to look around locally. Use forward slashes even on Windows. `/new` clears the conversation and current file selection. `/help` shows examples. `/exit` leaves the project.

[Live typing and HTML export](LIVE.md) work in the same session. Live mode sends unfinished text over SSH, including partial messages that might later become project questions. Type `/live off` before sensitive input. The launcher never adds file contents to previews. Folder work waits for submission and returns complete replies. To leave file access out entirely, start `ga1a chat`.

## Undo and reminders

**Undo a save.** Use `/undo` after a project edit. With automatic saves off, check the reverse diff and type `y` to restore the original bytes. Enter cancels. GA1A checks the backup and the saved file again after approval, keeps a backup of the replaced version and clears stale project context. A manual edit stops the restore. This covers the last save or both saves from the latest ISTA pair in this session, even after `/new`. Closing GA1A or using `/untrust` drops the undo shortcut. Older backups remain available manually. Desktop HTML exports are separate.

**Leave yourself a note.** Type `/remember Check the heading in index.html`, or `/remember` alone to review your last project request. Confirm with `y`. A new note replaces the previous one. Keep it to one line of up to 512 UTF-8 bytes. Notes are plain text on your computer, outside the checkout. Leave out secrets.

**Come back later.** Open the same folder and allow project access. Your note appears under **Last time**. Use `/resume` to approve sending it for a short, read-only progress check. The current sharing setting applies to selected excerpts. GA1A uses current files and the note, so it can pick up changes made in another editor. It does not reload an old session or replay a previous edit. `/forget` deletes the note and clears local project conversation. `/new` and `/untrust` leave the saved note in place.

**Check the connection.** Use `/doctor` in the workstation terminal, or run `ga1a doctor` from your shell if the connection has failed. This checks SSH, versions, authenticated gateway access, context size, sleep state, available RAM, temperature and project access. It generates no answer and sends no project contents. The shell check reports the launch folder's remembered access. The in-session check reports the actual choice.

## Install the workstation launcher

Use a trusted checkout of the current main branch on your workstation. The 1.13.0 release predates this client. The [headless Jetson](../SETUP.md#install-the-owner-tools) can stay on 1.13.0. Check that `ssh jetson` reaches your verified device and that key-based login works without interaction. One SSH session runs a [temporary helper](desktop_peer.py) with the installed Jetson terminal and preview libraries. The workstation [renders the prompt](desktop.py), searches the folder and owns all local saves. The helper receives text over SSH and exits with the session. No Cline, mounted drive, inbound workstation service or extra port is necessary.

With Python 3.10+ and OpenSSH installed, run the following from the trusted GA1A source checkout on macOS or Linux.

```sh
python3 -IB setup_ga1a.py
```

On Windows use Windows Terminal with the Python launcher and Windows OpenSSH client.

```powershell
py -3 -IB setup_ga1a.py
```

Add the printed directory to your user PATH if needed and reopen your terminal. The [installer](../tools/install_desktop.py) writes a self-contained Python application in `~/.local/bin` plus a command wrapper on Windows. The guided setup asks before replacing a recognised workstation launcher and prints the backup path. For offline client installation use `python3 -IB tools/install_desktop.py` on the workstation only. The Jetson has its own owner command at the same location. To uninstall, remove only the workstation files installed above and restore your previous launcher if applicable.

## Boundaries

- The [project client](project.py) keeps file questions and responses separate from ordinary chat history. It sends selected excerpts with relative paths, the request and up to three recent exchanges kept in memory. Each additional request resends that context. It allows three follow-up searches or reads per turn, six excerpts and 20,000 bytes of source text. Large projects may need a narrower question. The model can miss dependencies or propose the wrong fix.
- The [local reader](workspace.py) searches supported UTF-8 text up to 256 KiB per file, 4,000 files and 24 MiB per search. It skips links, nested repositories, dotfiles, common generated directories and sensitive names. It approximates positive `.gitignore` patterns within the chosen folder only. Check selections for confidential data including untracked files. See [privacy](../PRIVACY.md).
- Each edit replaces one unique block of reviewed text in one existing file. GA1A checks for stale inputs and saves the original bytes to `~/.local/state/ga1a-project/backups/`. To undo, compare the printed backup with the current file, then copy it back if appropriate. Backups are unencrypted and persist after exit. Avoid concurrent writers. Replacement preserves consistent line endings, UTF-8 BOM and ordinary POSIX permissions. Custom ACLs and extended attributes may change.
- Project mode never runs project commands, builds or tests. Review and test the change yourself. For explicitly planned multi-step jobs see the [worker](../ga1a_worker/README.md).

## Verification

From a source checkout run `python3 -B -m unittest ga1a_os.test_ista_modes ga1a_os.test_ista_harness ga1a_os.test_model_selection ga1a_os.test_unified ga1a_os.test_project ga1a_os.test_workspace ga1a_os.test_folder_trust ga1a_os.test_composer ga1a_os.test_undo ga1a_os.test_project_memory ga1a_os.test_doctor ga1a_os.test_setup ga1a_os.test_install_cli`. The [first file checks](../JOURNAL.md#17-december-2026--workstation-project-mode) and [unified prompt checks](../jetson/speed95/README.md) used disposable projects. The Mac ran live SSH sessions. Linux ran local tests. Windows has a wrapper and a submitted-text fallback. Native Windows launch, SSH and file handling remain unverified.

Six requests in each cell below used the same three prompts in both orders. Times start at Enter, after connection. The longer poem could keep streaming after the first word.

| Terminal | Immediate send, first word | Immediate send, complete | 750 ms pause, first word | 750 ms pause, complete |
| --- | ---: | ---: | ---: | ---: |
| Chat only | 338 ms | 623 ms | 47 ms | 86 ms |
| Chat and project | 349 ms | 602 ms | 29 ms | 50 ms |

These are rounded medians on one Mac and one Jetson. Small differences varied with order. Opening a file, checking source and waiting for approval take additional time. No files or search results were attached to these chat requests.
