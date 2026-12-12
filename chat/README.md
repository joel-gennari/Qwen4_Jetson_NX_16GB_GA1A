# Project Chat

Use the [LAN launcher](LAN.md) with `--project` for browser access from other devices. The instructions below describe the original Mac launcher. With LAN access the helper can run on the Jetson itself. Search, Preview and saved notes live on the helper host. Preview sends your question to the helper and displays its selected content on your device. Send calls the model.

## On the Mac

1. Open [Project-Chat.command](../Project-Chat.command) and choose the Git checkout. A subfolder selects its enclosing repository. Leave the Terminal window open. From the checkout you can also run `./Project-Chat.command "/path/to/repo"`.
2. Ask a question. Include a function name, error text or distinctive term when possible. **Preview** runs search locally and shows the selected excerpts and notes. Check for sensitive material before sending. If a preview changes before Send, preview again.
3. **Send** sends the conversation, selected source, recalled notes and your question to your Jetson through the existing SSH tunnel. Enter sends and Shift + Enter inserts a line. The Sources panel shows the files and ranges used for this turn. Click one to read it. The model has no write or command tools.
4. **Save note** records a short project convention or decision for later conversations. New chat clears the current conversation and keeps the saved notes. **Forget** removes a note and clears this window's conversation. It cannot recall data from a separate session, a previous request or a backup.
5. Control-C in the launcher Terminal ends this Project Chat. Closing the browser alone leaves the helper running. The ordinary [Qwen4 launcher](../Qwen4.command) shares the server but has no automatic file or note access. Use `./Qwen4.command stop` to close the tunnel and server when finished.

## Jetson power status

Select **Power status** in the header to read the active Jetson power mode, GPU limits and a temperature snapshot. Use **Refresh** for a new reading, including during generation. An active fan controller does not verify fan rotation or cooling capacity. The Mac helper uses the configured `jetson` SSH alias. A gateway running directly on the Jetson can read the same data locally. Gateways running elsewhere omit the control. The button sends no prompt and keeps the current draft. On the Mac, `./Qwen4.command --power-status` works without opening chat.

These checks are read-only. Power applies to the whole board and a change can require a reboot. See [Power and recovery](../POWER.md) for the proposed one-request switch and prerequisites.

## Keeping it fast

The default preserves ordinary keyword matches. When there are no file matches, it can use a small programming glossary and, on supported Macs, local English word vectors. Choose **Related words** to mix broader results into the four-file shortlist even when keywords matched. This can displace a useful file. An [independent 12-question check](UNSEEN.md) found one fewer target and slower searches with mixed results. Use Preview to compare before sending. With `QWEN4_SEMANTIC=0` only keyword, file and symbol matching is used.

Focused search targets up to four excerpts within 10,000 source bytes. Wider allows eight within 46,000 bytes. Framing and notes add to these budgets. Start focused. Use a fresh chat after substantial code changes or before changing tasks. Same-chat follow-ups keep the previous turns and avoid duplicating identical excerpts. **No new files** skips lookup for that turn. Earlier source and recalled notes can still be included. Search is lexical with symbol and dependency hints. Missing context can cause wrong answers. Try the [manual selector](../Project-Context.command) if the ranking misses.

Project Chat reads the current slot size on Send and reserves 2,048 output tokens by default and estimates framing conservatively with the Jetson tokenizer. A full chat asks you to start over. An unrelated request can evict the server's cached prefix. Reloading this tab can recover the open conversation from the running helper. There is no saved chat archive here.

The helper reports timings in the final response event under `stages`. Planning includes local search and note selection. Tokenization and capacity checks report separate request durations. Prompt processing uses the server’s `prompt_ms` when available. First nonblank final text and completion are measured from the start of Send in the helper. The displayed generation request time excludes preparation. Exact token counting stays enabled.

## Choosing context

Start with 32K for everyday work. To deliberately load a long project, close the old Project Chat session, then run `./Qwen4.command stop` and `./Qwen4.command --wide` from the checkout. Relaunch Project Chat. The larger profile supports 49,152 tokens across prompts, source, history and replies. It uses smaller batches, so the initial read can be slower. Select `--boost` after stopping to restore the 32K default, or `--t7` to restore the previous 32K model server. Boost adds [brief reminders](../jetson/contracts16/README.md) on some short first requests with thinking Off. Project excerpts, notes and follow-up turns normally bypass those rules. The file search budgets stay small in either profile. They control new excerpts per question. Larger windows allow more history, and the ordinary Qwen chat also supports pasting longer bundles.

## What carries across conversations

The Mac reuses the index across sessions, refreshing changed tracked files as you ask questions. The Jetson can reuse the beginning of a recent request while that slot remains available. Neither mechanism is a record of what you approved in earlier chats. Use saved notes for decisions such as “Only the latest request may update the UI.” The model weights never change.

After a successful reply, up to two **suggested notes** can appear below Project memory. They come from the latest user message using local English rules. No file excerpt or model answer is used as a source. Choose Review to put a suggestion in the editor, correct it as needed and select **Save note**. Dismiss drops the proposal. A new reply replaces pending suggestions. New chat and Forget clear them. A session reload can recover pending proposals while the helper runs. Filters can miss sensitive content. Check what you save.

## Privacy and requirements

The Mac stores a [search index](../index/README.md) and [explicit notes](../memory/README.md) outside Git in `~/.local/share/qwen4`. Both are private to the account and unencrypted. Keep secrets out. The index refreshes on search and covers eligible tracked working files, including local edits. Untracked and excluded files are skipped. Note recall favors keyword matches and recency within 3,600 bytes. A saved note holds up to 512 UTF-8 bytes. Only save information you want to send back to this Jetson.

Use Git, Python 3 with SQLite 3.43+ and FTS5, the configured jetson SSH alias and a modern browser. The local web app binds to a random loopback port with an ephemeral session key. Avoid sharing its launch URL. On the Mac, run `python3 -B -m unittest discover -s chat` for isolated checks. Run `python3 -B chat/compare.py` for a synthetic 742-file search. Add `--trial` to test automatic budget preview. Add `--live` with the tunnel open on an idle server to measure replies. The fixture uses a temporary home and no real project data.


### Browser verification

With Playwright and Chrome available, run `node chat/check_browser.cjs` for a temporary synthetic checkout. Add `--trial` to test automatic budget preview. Add `--live` to test the actual tunnel, arithmetic response and cross-conversation note recall. No real project or memory store is involved.

## Thinking

**Off** is the default. Choose **Short** for up to 512 reasoning tokens or **Full** for 1,536. Both use a total allowance of 3,072 tokens including the answer. Off reserves 2,048. Your choice stays in this tab until you change it or reload. Preview shows the selected budget locally. After Send the status indicates whether the server streamed a reasoning field. Only the final answer enters the conversation. Check the [paired coding results](../quality/README.md) before choosing a setting.

For an optional **Low · Trial** choice, launch `QWEN4_EXPERIMENTAL_LOW=1 ./Project-Chat.command`. This sends native low effort with thinking enabled and the same 1,536 cap as Full. It matched all three [simple edits](../quality/effort/README.md) faster but missed a required reply format on a separate task. Use Full for the established behavior. Restart without the variable to hide Low. Auto never selects Low.

The [experimental selector](thinking.py) uses English action words and length in the latest question. It ignores fenced code and inline backticks. Debugging, architecture and interacting constraints can trigger Full. Routine implementation can trigger Short. Simple questions generally get Off. It does not inspect files, notes or earlier turns. The [repair trial](../quality/repairs/README.md) found missed solutions. To evaluate it explicitly, launch `QWEN4_EXPERIMENTAL_AUTO=1 ./Project-Chat.command` and select **Auto · Trial**. Preview the choice or override it before Send. A normal launch hides this option.

## Saving decisions and fixes

Choose **Decision** for standing project rules and **Verified fix** for a solution you have tested. Include the relevant symbol or symptom in the fix. Decisions win ties between equally relevant notes. A fix normally needs a keyword match. To narrow it to one symbol or module, enter a name such as `Billing.retry` or `jobs/queue.py` before saving. The current question must then mention that name with matching case. Preview shows the name and fix together. Saving identical text with a new name replaces the old name. To remove the filter, forget the fix and save it again without a name. [Matching examples](../memory/RECALL.md). Earlier conversation context still carries forward. Only **Save note** persists the text. The labels describe your assessment. The helper never runs a fix or automatically saves a reply.
