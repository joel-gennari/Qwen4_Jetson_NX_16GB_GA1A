# Project Chat

Open Project Chat in a browser on a computer, tablet or phone. The **helper host** is the machine running the launcher. It searches a Git checkout on its own disk and keeps the index and saved notes there. The Jetson always runs the model.

## Start a session

- **Open the latest local app** — Double-click [Qwen4.command](../Qwen4.command) on the Mac. It starts a fresh GA1A helper with [Project files](#local-folders). Leave its terminal open. Use `./Qwen4.command --raw` for the model's built-in web interface.
- **Keep working while your Mac sleeps** — Open [Jetson Chat.command](../Jetson%20Chat.command) for [a private Jetson session](#jetson-chat-over-ssh) in Chrome.
- **Headless Jetson or Linux gateway** — Follow the [LAN setup](LAN.md) and run `python3 -B chat/lan.py "$LAN_IP" --project "/path/to/checkout"` from the source directory. Open the private link after trusting the verified certificate. Omit `--project` for plain chat. Everyone with the link shares the conversation and any enabled project access.
- **Editor on another computer** — Use the [API](LAN.md#coding-clients) with [Cline](CLINE.md) or Continue to work with files on that computer. API calls have their own context and bypass Project Chat.
- **Optional macOS launcher** — Open [Project-Chat.command](../Project-Chat.command) and choose a checkout in Finder or run `./Project-Chat.command "/path/to/repo"`. It starts a local helper and uses the [SSH connection](../SETUP.md#on-a-mac-with-an-installed-jetson).

Open the launcher after an update. It uses the files in this checkout, including local edits. It never pulls from Git or updates model weights. Existing tabs keep their original helper and conversation, even after a refresh. Mac helpers start a separate chat on each launch.

If **Send** opened a 403 page at `/api` and **Project files** did nothing, go back in the same tab and copy any unsent text before reloading. A helper started before folder support can still show the conversation in basic chat. For folders, reopen **Qwen4.command** and use the new tab.

## Jetson chat over SSH

Start with the model running and the `jetson` SSH alias set up. Open **Jetson Chat.command** on the Mac. The **Jetson chat** heading identifies this session. The launcher copies only the [listed helper files](jetson_chat.py) to a versioned directory under `~/.cache/qwen4-browser` on the board. The helper runs as your user on loopback. The SSH tunnel is private to this Mac. No system service or LAN listener is needed.

Wait until chat acknowledges your request before closing the lid. The Jetson checks the task and answers clear requests even if Chrome disconnects. If Qwen needs a decision, the question waits for you. Rejoining keeps the submitted file snapshot for that decision. Back to draft lets you edit the request. Reselect any local files before resending after a reload.

Leave the launcher running for automatic tunnel reconnection. Refresh to follow a running answer. Reopening **Jetson Chat.command** rejoins the session if the helper and browser files are unchanged. After an update it opens a separate session and leaves the old one running, including any pending answer. Reconnecting reads the latest state without submitting another prompt. Idle answer review needs an open, visible tab.

The conversation lives in the helper's memory. **New chat** clears it. Control-C closes the Mac connection. Each running version uses some memory until stopped or the board reboots. Save any needed replies first. Stopping a helper clears its conversation and leaves the model running.

| From the repository root | Effect |
| --- | --- |
| `./"Jetson Chat.command" --list` | Show running session IDs. An older unversioned session appears as `legacy`. |
| `./"Jetson Chat.command" --session ID` | Rejoin a specific chat using an ID from the list. |
| `./"Jetson Chat.command" --stop` | Stop the current version when idle. Add `--session ID` to stop a particular version. |

## Edit one document

1. Click the paperclip beside the question or drop one file into Project Chat. Check the name, size and contents. You can close the window now without sending anything.
2. In the development build, highlight a passage in text or Markdown and click **Edit selection** to leave surrounding text on your computer. The green highlight shows what will be sent. Choose **Use whole file** to return to the entire document. HTML always uses the full page.
3. Ask for an edit such as “Change Friday to Saturday and leave the times alone.” Choose **Send** or press Enter. Shift+Enter adds a line.
4. **Changes** marks removals in red and additions in green. Compare **Original** and **Edited** before saving. For another pass, enter a request and select **Revise**. Each pass starts with the latest revision. The comparison always uses your original.
   A selection stays active for follow-up edits. Open **Edited** to see it. To switch passages, choose **Use whole file** and highlight the new passage in the latest text. Choose the whole file if the model needs context from other sections.
5. Choose **Save a copy**. This downloads the full file even after a selection edit. Look in browser downloads for a name like `agenda - edited.md`. Your browser controls the final folder and any filename conflicts. Close the document when done. Save before leaving the tab.

Use UTF-8 plain text, Markdown or a complete HTML page up to 48 KiB. Word and PDF files need conversion first. Each edit sends the selected passage or current file text and request to the helper and model without your filename, project context or conversation. It stays out of chat history. Cancellation discards the pending result. A busy model may finish processing the prompt before it stops.

The model must return the full document within its context and output limits. Try a shorter file if the reply cuts off. An edit can omit details even if generation completed. Review carefully. HTML appears as text. Treat the downloaded code as untrusted.

## Local folders

Open **Project files** at the top left in desktop Chrome. **Open folder** lists supported text and code files on this device. The folder can contain a story, notes or source code. Git is optional. Filter by relative path, use **View** to inspect a file locally and tick files to include them. The root `AGENTS.md` is selected by default, regardless of capitalisation. Untick it to omit it. The model receives that file as project guidance and other files as reference material.

**New project** lets you edit the starting instructions and choose a parent directory. Chrome requests write access to create a new subfolder and its `AGENTS.md`. Existing projects stay untouched on open. **Create AGENTS.md** adds a starter only when missing. Use your editor for later changes. **Refresh** finds new files. Browsers without the directory picker may offer read-only folder selection instead.

The composer lists selected files. **Preview** sends those files to the helper for context review. **Send** includes them with the request to the Jetson. Selections persist across turns in this tab, including New chat. Reloading or disconnecting drops the folder connection. A previously sent file stays in the shared conversation until you clear it with **New chat**. Start a fresh chat when switching projects. If the helper also has a Git checkout open, its retrieval and notes remain separate and can be included alongside browser files.

Select up to 32 UTF-8 files totalling 48 KiB per turn. The browser filters hidden files, common dependency folders and some sensitive names. Inspect files for secrets yourself. A changed file after a context preview requires another preview. A question awaiting clarification keeps the snapshot you submitted. No folder handle or unselected file list is sent to the helper.

## HTML preview

Use **Show preview** under a finished HTML block. On wide screens the preview opens beside chat. **Restart** reloads that block. **Close** removes the frame and its permission. The **Preview** button beside Send still shows the context for a question.

**Preview unavailable · Incomplete HTML** means the block appears cut off. Chat checks for an unfinished code fence or an unclosed script or style tag before offering a preview. **Copy code** still works. Use the complete block in a later answer or ask Qwen for the whole file. A preview button cannot guarantee the code will run.

The browser runs the selected block only on request. For supported external imports it lists the sites first. **Allow once** permits the preview to load Three.js 0.160.0 (`three.module.js` or `three.min.js`) and OrbitControls from the listed UNPKG or jsDelivr hosts. Other versions, remote assets and arbitrary library URLs are blocked. This does not give the model a web tool. Review code before running it, especially if it includes private content. The sandbox cannot guarantee that code is safe or that a large scene will perform well.

## Work with a project

1. Ask a question. Include a function name, error text or distinctive phrase. **Preview** sends the question to the helper and returns the selected excerpts and notes to the browser. Review them for sensitive information before sending.
2. **Send** passes the conversation, selected code, recalled notes and question to the model. Enter sends and Shift + Enter inserts a line. Select a source to read the excerpt. This helper cannot edit files or run model commands.
3. **Copy code** appears below each code block when the answer finishes. It copies only that block. If the browser blocks clipboard access, the code is selected so you can use your device’s Copy command.
4. **Save note** records a convention or decision for this checkout. **New chat** clears the conversation and keeps saved notes. **Forget** removes a note and clears the helper's conversation. Other devices may still display earlier replies.
5. Control-C in the launcher terminal ends the session. Closing a tab leaves the helper running. Stopping the gateway leaves inference available on the board.

## Jetson power status

Select **Power status** in the header to read the active Jetson power mode, GPU limits and a temperature snapshot. Use **Refresh** for a new reading, including during generation. An active fan controller does not verify fan rotation or cooling capacity. The Mac helper uses the configured `jetson` SSH alias. A gateway running directly on the Jetson can read the same data locally. Gateways running elsewhere omit the control. The button sends no prompt and keeps the current draft. On the Mac, `./Qwen4.command --power-status` works without opening chat.

These checks are read-only. Power applies to the whole board and a change can require a reboot. See [Power and recovery](../POWER.md) for the proposed one-request switch and prerequisites.

## Keeping it fast

The default preserves ordinary keyword matches. When there are no file matches, it can use a small programming glossary and, on supported Macs, local English word vectors. Choose **Related words** to mix broader results into the four-file shortlist even when keywords matched. This can displace a useful file. An [independent 12-question check](UNSEEN.md) found one fewer target and slower searches with mixed results. Use Preview to compare before sending. With `QWEN4_SEMANTIC=0` only keyword, file and symbol matching is used.

Focused search targets up to four excerpts within 10,000 source bytes. Wider allows eight within 46,000 bytes. Framing and notes add to these budgets. Start focused. Use a fresh chat after substantial code changes or before changing tasks. Same-chat follow-ups keep the previous turns and avoid duplicating identical excerpts. **No new files** skips lookup for that turn. Earlier source and recalled notes can still be included. Search is lexical with symbol and dependency hints. Missing context can cause wrong answers. Try the [manual selector](../Project-Context.command) if the ranking misses.

On Send, the helper counts the conversation, selected sources and question with the Jetson tokenizer and adds a margin for formatting. Browser replies automatically get up to **16,384 tokens** from the space left in the current context. A 32,768-token context with 20,000 tokens already counted leaves 12,768 for thinking and answering. Qwen can finish early. A long answer takes more time and leaves less room for follow-ups.

The helper asks you to shorten the input or start over if fewer than 3,072 tokens remain with thinking enabled, or 2,048 with thinking off. It keeps earlier turns intact. The isolated 4K lab retains those smaller fixed limits. An unrelated request can evict the server's cached prefix. Reloading this tab can recover the open conversation from the running helper. There is no saved chat archive here.

The helper reports timings in the final response event under `stages`. Planning includes local search and note selection. Tokenization and capacity checks report separate request durations. Prompt processing uses the server’s `prompt_ms` when available. First nonblank final text and completion are measured from the start of Send in the helper. The displayed generation request time excludes preparation. Exact token counting stays enabled.

## Choosing context

Start with 32K for everyday work. For a long project, close the helper and [switch an idle board to wide](../SETUP.md#inference-profiles). Relaunch Project Chat. The larger profile supports 49,152 tokens across prompts, source, history and replies. It uses smaller batches, so the initial read can be slower. Select `boost` after stopping to restore the 32K default, or `t7` to restore the previous 32K model server. Boost adds [brief reminders](../jetson/contracts16/README.md) on some short first requests with thinking Off. Project excerpts, notes and follow-up turns normally bypass those rules. The file search budgets stay small in either profile. They control new excerpts per question. Larger windows allow more history, and the ordinary Qwen chat also supports pasting longer bundles.

## What carries across conversations

The helper reuses the index across sessions, refreshing changed tracked files as you ask questions. The Jetson can reuse the beginning of a recent request while that slot remains available. Neither mechanism is a record of what you approved in earlier chats. Use saved notes for decisions such as “Only the latest request may update the UI.” The model weights never change.

After a successful reply, up to two **suggested notes** can appear below Project memory. They come from the latest user message using local English rules. No file excerpt or model answer is used as a source. Choose Review to put a suggestion in the editor, correct it as needed and select **Save note**. Dismiss drops the proposal. A new reply replaces pending suggestions. New chat and Forget clear them. A session reload can recover pending proposals while the helper runs. Filters can miss sensitive content. Check what you save.

## Privacy and requirements

The helper host stores a [search index](../index/README.md) and [explicit notes](../memory/README.md) outside Git in `~/.local/share/qwen4`. Both are private to the account and unencrypted. Keep secrets out. The index refreshes on search and covers eligible tracked working files, including local edits. Untracked and excluded files are skipped. Note recall favors keyword matches and recency within 3,600 bytes. A saved note holds up to 512 UTF-8 bytes. Only save information you want to send back to this Jetson.

Use Git, Python 3.10+ with SQLite 3.43+ and FTS5, and a modern browser. Only a separate host needs an SSH tunnel. The macOS launcher’s web app binds to a random loopback port with an ephemeral session key. Avoid sharing its launch URL. On the Mac, run `python3 -B -m unittest discover -s chat` for isolated checks. Run `python3 -B chat/compare.py` for a synthetic 742-file search. Add `--trial` to test automatic budget preview. Add `--live` with the tunnel open on an idle server to measure replies. The fixture uses a temporary home and no real project data.


### Browser verification

With Playwright and Chrome available, run `node chat/check_browser.cjs` for a temporary synthetic checkout. The mock check uses a separate browser tab to exercise Response options with simulated available and unavailable runtimes. It never switches the physical board. Add `--trial` to test automatic budget preview. Add `--live` to test the actual tunnel, arithmetic response and cross-conversation note recall. No real project or memory store is involved.

## Small inputs

Open **Options → Small inputs** to look for counterexamples when the usual tests pass. Choose integers 0–40, all 120 lists of length 1–4 over −1 through 1, or all 155 lists of length 1–3 over −2 through 2. The wider range tests distinct positive and negative values, such as a run that gets larger. Use only a set that fits the function’s contract. Click the JSON inputs to select them and copy them to your own test harness. Obtain expected results from a trusted implementation or an independent calculation. Keep untrusted code isolated.

Paste the expected and actual arrays in the same order, using safe JSON integers only. **Compare** works locally. If there’s a mismatch, review the first failure and first pass, or two failures when none pass. **Use in Test repair** places those two lines in the composer. Review the function, select a thinking budget and preview before sending. The arrays stay in this tab. New chat or a completed repair clears them. Matching on these inputs cannot establish correctness. [See the replication](../quality/search23/README.md).

## Response options

Use the **Direct decoding** switch beside Thinking for the next reply. Hover over, focus or tap **?** to see the [Direct decoding comparison](../quality/norm23/README.md#direct-decoding-fallback) and time cost. It stays in sync with the switch in **Options**. You can use it with Thinking off, Short or Full. The measured 12/12 result used the 4K lab with Short on nine reviewed repairs, with the original first attempts on boost. In [a separate 32K comparison](../quality/direct25/README.md), Direct gained two of 30 with Thinking off and lost two of six with Short. Leave it off for routine answers.

Choose **Options** above the message box for the other experiments. Hover over, focus or tap the **?** beside any switch to see the measured tradeoffs and when to use it. Help works even when the switch is disabled. Press Escape to dismiss the explanation.

**For frequent Direct replies**, start [a 32K session](../jetson/resident24/README.md) with `./Qwen4.command --resident` or `./Project-Chat.command --resident` on a configured Mac. Switching between ordinary and Direct replies skips the per-turn reload. The session suspends normal port 8094 until you close the helper with Control-C. Looping and expert changes are disabled here.

**For a single 4K experiment**, the switches start off. They require the [private experimental runtime](../quality/norm23/README.md) and `QWEN4_EXPERIMENTAL_LAB=1` on the chat host. On macOS, run `./Qwen4.command --lab` for plain chat or `./Project-Chat.command --lab` for a project to enable these controls for one session. On the Jetson, prefix your existing chat launcher with `QWEN4_EXPERIMENTAL_LAB=1`. Only enable this on a trusted single-user setup. Anyone with access to that chat can request a trial. Ordinary chat, [Thinking](#thinking) and [Test repair](#test-repair) work without the experimental runtime.

| Control | What changes | When it resets |
| --- | --- | --- |
| Thinking | Gives Qwen a reasoning budget before the reply. Larger budgets can take longer. | Change the selector or reload the tab. |
| [Check task](CHECK_TASK.md) | Show the goal and plan. Ask if a decision is missing. | Starts on. Stays as selected until reload, New chat or Forget. |
| [Check answer](#check-answer) | One more request for a second opinion using this question and the original answer. | After one completed reply or New chat. |
| Think while checking | Allow 512 reasoning tokens for the review only. Requires Check answer. | With Check answer. |
| Test repair | Includes a reported failure and a second result you reviewed. Run and verify tests yourself. | After one completed reply or New chat. |
| [Adaptive prompt batching](#adaptive-prompt-batching) | In the updated 32K session, use smaller chunks for prompts of 129–512 tokens. Independent of Thinking and Direct decoding. | After one completed reply or New chat. |
| Direct decoding | Uses one pass and the usual eight experts in the isolated session. [A slower replay](../quality/norm23/README.md#direct-decoding-fallback) gained two complete projects. | After one completed reply or New chat. |
| Looping | Runs layers 16–23 three times per token. Earlier [placement tests](../quality/probe22/README.md#eight-layer-placement) found an additional solve but fewer fixes per hour. | After one completed reply or New chat. |
| More experts | Routes each token to 16 experts instead of 8. The extra work can slow generation. | After one completed reply or New chat. |
| Token calibration | With More experts on, scales the routed weights by the ratio of the top 16 to top 8 probability sums for that token. The shared expert stays unchanged. [Implementation proposal](https://github.com/sgl-project/sglang/issues/57122) | With More experts. |

Select Direct decoding, Looping or More experts. Turning one on clears the other two. Thinking stays independent. **Preview** shows your selection and context without starting the experiment. Keep the question short and consider **No new files** in a fresh conversation to fit the smaller window.

**Send with a 4K experiment** requires an idle Jetson. Each experimental turn pauses normal chat, loads a separate 4K session without speculative drafting, generates the answer and restores normal chat. Allow roughly 50 seconds for loading and restoration together, in addition to generation. Other clients can lose access during the switch. Check your selected options after a failure before sending again. The browser does not automatically retry.

## Calculator

For a standalone maths, optimisation or exact-text question, choose **Preview**. If GA1A recognises the task it offers **Calculate**. You can also start the question with `/calculate` and choose **Send**. For example, try `/calculate What is 15 times 3/4 plus 5/8 as a reduced fraction?` The exact result is `95/8`.

A complete [single-machine schedule](../quality/calculation51/README.md#single-machine-scheduling) runs locally without asking Qwen4. To specify the operation, use a [selector](../quality/calculation51/README.md#load-one-operation) such as `/calculate @calc Compute 17 times 6.` For other calculations GA1A asks Qwen4 for one structured operation and runs a [bounded calculator](../quality/calculation51/README.md#supported-operations) on the helper host. Include all necessary values in the question. The model receives the question and operation instructions using the idle 32K service, Full thinking and a 3,072-token limit. It skips project search, history, notes, attachments, Check task and reviews. Use ordinary chat with empty Fixed input. The result opens separately and leaves the draft and transcript alone.

Check the proposed operation, inputs and source references in the result before relying on it. A valid operation can misinterpret a problem. A rejected operation stops without a second call. Remove the command to send normally. Standard Send and raw API calls do not execute calculations. Restart the updated helper to see this feature.

## Reasoning specialists

The [paired tests](../quality/loop51/README.md) support automatic guidance for exact text and optimisation requests, and a short format reminder for functions described in prose. When the question already supplies a signature, or asks for ordinary maths or a constrained response, the default stays general. The commands below always request the full profile.

Ask normally or start the task with one command. **Preview** shows the selected workflow, its source and the exact extra instructions. The original question remains visible to Qwen4. Commands apply to that request only.

| Example | What the guidance checks |
| --- | --- |
| `/math A pump moves 14 litres in two minutes. How much can it move in 17 minutes?` | Units, equations, exact arithmetic and final simplification. |
| `/algorithm Find a minimum-cost path through this network.` | Valid transitions, ties, boundaries and coverage. For a coding task, preserve the supplied function signature or derive the interface from the description and examples. |
| `/exact-text Extract every third character from "bfcykdzu".` | Literal characters, indexing, separators, runs and expected output length. |
| `/constraints Write exactly three sentences about bats. Use no commas.` | Counts, required or excluded content, position and formatting. |
| `/plain Calculate the median of 4, 7 and 9.` | Skip specialist guidance and snippet reminders. Check task, Thinking and review settings remain independent. |

The [local matcher](specialists.py) uses words from the current request. It looks for a concrete operation and its subject, such as calculating a percentage, finding a shortest path or extracting characters. Simple questions may stay general. Vague, mixed or non-English tasks can be misclassified. Use a command to override the choice. Put the instruction outside code fences and quotation marks. Fixed input, attachments, search results, notes and earlier answers cannot pick the workflow. A system default is available in the [editor bridge](CLINE.md#how-decisions-work).

These instructions add no model calls, calculator or code execution. They use some context and do not guarantee correctness. Checks suggested by the model still need verification. For a separate second opinion, turn on [Check answer](#check-answer). The original answer stays in chat. Raw `/v1` requests bypass the specialists.

## Design specialists

Ask normally. The updated GA1A helper checks the current question for a clear design request. **Preview** shows the selected specialist, how it was chosen and the exact guidance before sending. A live reply shows the selection beside QWEN4. To steer a particular task, start the question with one command and a space.

| Example | Effect |
| --- | --- |
| `/design-critique The activity panel is empty below a list of orders. What could confuse someone?` | Review the user's path, hierarchy, feedback and accessibility. Prioritize specific fixes. Default to feedback. |
| `/frontend Move the message inside the activity panel and keep both actions usable on mobile.` | Guide implementation, layout, responsive behaviour, focus and preservation of existing controls and data. |
| `/ux-writing Rewrite the empty-state message. Filters hide all matching activity. A Clear filters button is available.` | Give usable wording that preserves the actual state, available actions and placeholders. |
| `/auto-design Does this screen make it clear what happened?` | Ask Qwen4 to choose between the three specialists and general chat. Experimental. |
| `/plain Review this screen.` | Skip specialist guidance for this request. Check task and Thinking stay as selected. |

The [local rules](specialists.py) recognize English requests such as “Review this dashboard”, “Build a settings page” and “Shorten the button label”. They look for a matching action and object. Ambiguous wording can miss or misroute. When several distinct workflows match separate clauses, the helper stays general. Narrow requests for exact HTML entity encoding or CSS declarations use **Exact output**, a short formatting reminder without the full frontend instructions. Use `/plain` to skip automatic guidance. A leading command always wins, including for other languages. The helper also accepts `/design:design-critique`, `/frontend-design` and `/design:ux-writing`. If you change a previewed request, preview it again.

In browser chat only the current question selects the workflow. Put examples or pasted code in **Fixed input** or fenced blocks. Selected files, notes and earlier turns cannot pick a specialist. Include relevant markup, styles or a description of the visible state. This text-only helper cannot inspect a running page on its own.

**Optional model selection.** Start with `/auto-design` to have Qwen4 choose among design workflows and general chat only. It classifies the task twice, with the menu order reversed. Preview shows the possible guidance locally. Sending adds up to two cold requests, up to 12 tokens each. Only matching valid votes apply a specialist. Mixed, uncertain, invalid or failed votes fall back to general chat. Votes use the current question, including text pasted inside it. Keep data in Fixed input or attachments. They never include those fields, project search, notes, history or tool results. A clarification keeps the same choice. [Measured results](../quality/verify49/README.md) support keeping this opt-in.

**To check the answer**, choose **Options → Check answer → Think while checking** before sending or **Review last answer · Short** afterwards. On strict output requests with `/auto-design`, Short verification uses the ordinary review wording with the coding route and server sampling defaults for penalties. The review is a fresh request to the same model. The first answer stays visible and in history. Verify the suggestion before using it.

Ordinary local selection adds no model call. The helper keeps the original request, including any command. Only the answer request and its private draft receive the extra guidance. It consumes some context and stays out of later chat history. Each new question starts fresh. No new execution, file permissions or automatic changes. [Cline](CLINE.md#how-decisions-work) shares the same profiles for the duration of a task. The raw model UI and `/v1` bypass them. See the [Jetson comparisons](../quality/design48/README.md) and [routing limitations](../quality/routes48/README.md).

## Check task

[Check task](CHECK_TASK.md) starts on. The switch and **?** are beside Options. Use up to 16 KiB for your question and 48 KiB for optional **Fixed input**, subject to context limits. Browser text fields can normalize line endings. Preview shows selected files, notes and text without calling the model.

The check uses up to 256 thinking tokens. Clear tasks proceed with the goal and plan visible. If Qwen asks a question, respond with a complete rule (up to 4 KiB) or go back to edit. The original request and data remain intact. With standard decoding and batching, [private drafting](CHECK_TASK.md#draft-while-asking) starts automatically if Qwen proposes a rule. Confirm to use that work or type a correction to drop the proposed answer. A separately prepared [shared helper](CHECK_TASK.md#automatic-component-reuse) may be rechecked on a correction. A correction can take a few extra seconds. Only the confirmed rule and final exchange enter history. The displayed plan is temporary and can be wrong.

The helper checks the task, fixed data, selected context and options again before accepting a one-use confirmation. Changed files, a newer check in another tab or a reset can require a fresh check. If the check is incomplete, choose **Back to draft** or **Continue without checking** for this message only. Hidden reasoning is never shown or added to chat history. Fixed input stays out of the project note suggestion step.

The helper requests prefix reuse on the same server. The actual token count appears after generation. Other traffic can evict the cached prefix. Direct decoding and small adaptive batches disable answer reuse. A separate 4K lab cannot share the ordinary server's cache. Answer options, including Check answer, apply after the task check. [Trial and caveats](../quality/clarify31/README.md).

## Adaptive prompt batching

Start the [updated 32K session](../jetson/resident24/README.md#add-adaptive-prompt-batching) and open **Options → Adaptive prompt batching**. The switch is disabled on ordinary boost, the 4K lab and older resident servers. It applies only to the initial answer. An optional second opinion uses its usual settings.

The model reads the exact same request. The server counts the formatted conversation, including earlier turns, any notes and source excerpts. From 129 to 512 tokens inclusive, it processes at most 128 prompt tokens at a time and skips prompt cache reuse for that request. For shorter or longer inputs the usual 1,024-token limit and existing reuse policy apply. Direct decoding still disables reuse independently.

Preview describes the rule. Send reports the actual limit and number of chunks after generation. A chunk can be smaller than the limit. In particular, a cached follow-up may need only a short suffix. A different calculation order can affect the answer. Test the result and allow for extra time before the first word. [Measured results](../quality/adaptive29/README.md).

## Idle review

**On by default.** Use **Options → Idle review** to turn it off. Three quiet seconds after an unchecked final answer, the visible tab asks Qwen to revisit the task. Check answer takes precedence. Provisional drafts and truncated replies are skipped.

Qwen sees the approved conversation, source excerpts, confirmed clarification and final answer. It revisits the Check task plan, visible warnings, reported failures and possible omissions. Simple Python and JSON checks provide extra evidence. The [reviewer](../quality/IDLE_REVIEW.md) works across languages and challenges its own counterexamples. Model predictions are untested. A quiet review can miss a bug.

- A 💡 shows the concern, evidence and suggested fix. **Ask Qwen to recheck · Short** requests one alternative with that evidence. The original remains in history. Verify changes with your own tests.
- **Stop**, typing, hiding the tab or sending another question cancels the check. A new chat or reload restores the default. Findings expire after ten minutes. No code runs and no files change.
- Review uses the model slot even when answer thinking is off. Work can displace cached context. [Measured switching delay](../quality/review44/README.md) reached 3.05 seconds during a long prompt. Use the same gateway for [Cline](CLINE.md#idle-review) and API traffic so a new request can interrupt the active review.

## Project review

Open **Review** in the header. On small screens look for the bell. Hover over, focus or tap **?** beside the title for setup help, including how [Cline](CLINE.md#idle-review) handles the last answer. The badge and tab title count unread results. Opening the list keeps them unread. **Elaborate** opens a warning and marks it read. The latest answer warning is temporary and follows the [Idle review](#idle-review) rules above.

With a Git checkout open, turn on **Review this project while idle** to keep a separate queue. This is optional for each project. From then on, completed browser answers with selected files add those files to the watch list. The helper can reread the selected ranges, including later edits, and send them to your Jetson. It can keep working after the tab closes. Keep the helper, model and any required tunnel running. Plain chat and Cline sessions do not add files to this queue.

| Action | Result |
| --- | --- |
| **Recheck** or **Recheck all** | Reopen one or all project warnings against current code. A changed file retires earlier evidence. “Could not reproduce” still needs human verification. Recheck on the temporary answer repeats that answer’s check with its original context. |
| **Elaborate** | View evidence and a proposed fix. For an active project warning Qwen can add impact, reproduction steps and assumptions. Use **Copy** inside this window for follow-up research. |
| **Propose fix** | Prepare an unsent request in the composer. Check the context before sending. Project Chat cannot apply edits. |
| **Clear** | Remove that warning. New evidence after an edit can raise it again. |
| **Turn the switch off** | Pause model work and retain the queue. **Clear and stop** deletes the project report and watch list. New chat keeps them. |

The [worker](project_review.py) waits for three quiet seconds and yields to new work and ordinary answer review. It saves progress after each model call. It checks for changes about every 30 seconds when caught up. Model use can displace cached context and delay the next task. Use one helper per project. Direct connections to the model bypass cancellation.

Each group contains up to eight eligible tracked files from one selection. The worker limits each file to 1 MiB and shares a 16,000-byte excerpt budget across the group. It follows visible warning lines and review titles, checks up to three additional risks from a scan and asks Qwen to challenge concrete counterexamples before alerting. It keeps up to 24 groups and six findings per group. A full queue can miss new work. Three failed requests leave a check available for manual retry. A quiet report cannot establish correctness.

[Queue tests](test_project_review.py) and [browser checks](check_browser.cjs) use disposable projects and scripted replies. Accuracy and time per verified fix still need live measurement.

## Check answer

**Decide after seeing the answer.** Leave Check answer off, test the reply, then choose **Options → Review last answer · Short**. This button appears only for the most recent unchecked answer and makes one new request with a 512-token reasoning budget. You can use it once before sending another question. A stale tab cannot review a different turn. Your draft and any unsent test results stay out of the request. Use Test repair if you want to send evidence. [Measured tradeoffs](../quality/fallback28/README.md)

**Decide before sending.** Open **Options → Check answer** for one reply. It works on ordinary chat as well as the two optional runtimes. Use it when the current question includes the whole problem. **Preview** identifies the extra request. It sends nothing to the model until you press **Send**.

After the original answer finishes, the [reviewer](answer_check.py) asks the same model to look for an edge case and either repeat the answer or return a correction. It sends the latest question, this turn’s new excerpts and notes, and the first answer. It omits earlier turns, previously reused excerpts and hidden reasoning. The review uses ordinary drafting and disables prompt reuse. By default the review has Thinking off with a 2,048-token limit. **Think while checking** adds a 512-token reasoning budget inside a 2,560-token limit. This leaves the main Thinking selection unchanged. [Synthetic tests](../quality/review27/README.md) used shorter total limits of 128 and 1,536 respectively. [Live check](REVIEW.md). With the 4K lab it waits for normal service to return. A review can evict the cached prefix for a follow-up.

A different answer appears in an expandable panel. If they agree, you’ll see that the answer was repeated. Neither outcome establishes correctness. No code executes. The original remains in the conversation used by the model. Paste the alternative into your next question to discuss it. The browser can recover the comparison on reload while the helper stays open. New chat clears both. If the first answer hits its token limit, the panel identifies it as partial and the reviewer can suggest a complete replacement. If the review would exceed the context window, fails or reaches its own limit, the original stays visible.

## Thinking

**Short** is the browser default. Turning off Check task restores Off unless you changed the thinking selector. Choose **Short** for up to 512 reasoning tokens or **Full** for 1,536. Reasoning counts toward the [automatic reply limit](#keeping-it-fast). Your choice stays in this tab until you change it or reload. Preview shows the selected thinking budget locally. During generation the status shows the current reply limit. Only the final answer enters the conversation. Check the [paired coding results](../quality/README.md) before choosing a setting.

**On failure** starts with Off. After the first answer, paste a failing test summary, traceback or a line like `Bug: parse_date returns today for empty input. Expected None.` The helper chooses Short for that message only. It looks at the latest question, so a later request without a failure signal goes back to Off. Use Preview to check or override the budget. The selector recognizes common English failure reports and some Python, Go and Jest output. It can miss other formats or misread an example. For an existing bug in a new chat, choose Short or Full directly.

A [live three-turn check](../results/2026-12-13/lab-20/chat.jsonl) confirmed Off → Short → Off. The [probe](check_failure.py) checks the reasoning signal on a synthetic follow-up. It does not measure whether a fix works.

One Send makes one generation request. Chat keeps conversation history and cannot inspect your terminal, run tests or apply changes. Review the answer and rerun the relevant tests. Stop on a repeated failure until you have new information. API clients control their own budgets. The [measured retry workflow](../quality/round19/README.md#independent-short-result) used fresh single-function requests with two test outcomes. Those scores do not measure the chat selector.

For an optional **Low · Trial** choice, set `QWEN4_EXPERIMENTAL_LOW=1` before the launcher command on the helper host. This sends native low effort with thinking enabled and the same 1,536 cap as Full. It matched all three [simple edits](../quality/effort/README.md) faster but missed a required reply format on a separate task. Use Full for the established behavior. Restart without the variable to hide Low. Auto never selects Low.

The [experimental selector](thinking.py) uses English action words and length in the latest question. It ignores fenced code and inline backticks. Debugging, architecture and interacting constraints can trigger Full. Routine implementation can trigger Short. Simple questions generally get Off. It does not inspect files, notes or earlier turns. The [repair trial](../quality/repairs/README.md) found missed solutions. To evaluate it explicitly, set `QWEN4_EXPERIMENTAL_AUTO=1` before the launcher command and select **Auto · Trial**. Preview the choice or override it before Send. A normal launch hides this option.

## Saving decisions and fixes

Choose **Decision** for standing project rules and **Verified fix** for a solution you have tested. Include the relevant symbol or symptom in the fix. Decisions win ties between equally relevant notes. A fix normally needs a keyword match. To narrow it to one symbol or module, enter a name such as `Billing.retry` or `jobs/queue.py` before saving. The current question must then mention that name with matching case. Preview shows the name and fix together. Saving identical text with a new name replaces the old name. To remove the filter, forget the fix and save it again without a name. [Matching examples](../memory/RECALL.md). Earlier conversation context still carries forward. Only **Save note** persists the text. The labels describe your assessment. The helper never runs a fix or automatically saves a reply.

### Test repair

Use **Chat** for general debugging. Hover over, tap or focus the **?** beside the dropdown for a sample test report. Choose **Test repair** when you have a failing function and know the expected result. Paste the intended behavior and failing function in the question box. Include outcomes like these in the new field.

```text
PASS pages(0) expected 1
PASS pages(1) expected 1
FAIL pages(4) expected 2, got 1
```

Use one line per result with PASS, FAIL or ERROR. **Preview** shows the first failure and first passing comparison, or another distinct failure if none passed. All-pass reports stay in the browser. Check the prompt, choose **Short · 512** for the budget used in the trial and press **Send**. Chat requests one correction with the selected context and thinking budget. Check task adds a planning request. Selecting Check answer adds a separate review. The response mode returns to Chat on completion. Thinking stays as selected. Test the revised function and caller before accepting. Stop after one failed correction and investigate.

The [experiment](../quality/probe22/README.md) used a local reference implementation to check small inputs and sent two outcomes in a fresh prompt. Project Chat relies on results you supply. It cannot generate trusted expected values, execute code or verify that a repair works. Start a new chat with No new files for a standalone request. The browser workflow has separate mock coverage and does not reproduce the exact benchmark prompt.
