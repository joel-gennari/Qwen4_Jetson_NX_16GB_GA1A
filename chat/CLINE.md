# Cline with a headless Jetson

Use the [OpenAI Compatible provider](https://github.com/cline/cline/blob/main/docs/provider-config/openai-compatible.mdx) in Cline. The Jetson does inference. Cline runs on the computer with your editor, reads files and proposes changes there. You can leave the repository on that computer. You do not need a copy on the Jetson or the gateway’s `--project` option.

## How much client do you need?

| Goal | Starting point | What gets sent |
| --- | --- | --- |
| Ask once | `printf '%s\n' 'What is a mutex?' \| ga1a ask` | One submitted question plus model instructions. No planner, chat history or tools. |
| Talk through a design | [`ga1a`](../ga1a_os/LIVE.md) | Conversation and, when live mode is enabled, unsent drafts. |
| Make a series of known edits | [GA1A worker](../ga1a_worker/README.md) | Goal, rules, current step and selected files. A reviewed plan and isolated copy are required. |
| Explore files with a coding agent | Cline | Agent instructions, tools and client-selected history and context. Check file access and approvals. |

On the [same connectivity request](../quality/stream92/cline_check.py), `ga1a ask` used **58 input tokens** and returned the exact marker. [Cline CLI 2.14.0](../results/2026-12-16/lab-92/cline.json) used **11,106** in its answer step plus 244 for the planner on 1.10.1. Cline returned a tool completion and the one-shot command returned plain text. These were separate runs with different capabilities and package versions. The comparison measures prompt size on a tiny task. It cannot predict the cost of a large edit. Follow-ups can reuse cached tokens.

**Other options to test.** Cline documents a [compact prompt for local models](https://github.com/cline/cline/blob/main/docs/running-models-locally/overview.mdx) where available. [Continue Chat](https://docs.continue.dev/ide-extensions/agent/quick-start) omits tools and lets you [choose context](https://docs.continue.dev/ide-extensions/chat/context-selection). [Aider Ask](https://aider.chat/docs/usage/modes.html) can run with [`--map-tokens 0`](https://aider.chat/docs/config/options.html) to disable the repository map. These configurations have no GA1A performance or compatibility results yet. Disable automatic context only when you know which files matter.

## Isolated Cline CLI

Use a trusted workstation with Cline CLI **2.14.0** on PATH. Check `cline --version` first. The [launcher](cline_session.py) refuses other versions. Open Terminal in a trusted project folder, initially an empty test directory. With SSH alias `jetson` configured and the model running, use the absolute path to this checkout.

```sh
python3 -EsB /path/to/Qwen4/chat/cline_session.py --jetson --no-thinking
```

The launcher opens a temporary SSH tunnel to the raw Jetson model and closes it on exit. Other local programs can access the raw server through this loopback port while open. The editor bridge, key and review panel are local to the workstation. This is a separate CLI session. Existing Cline, VS Code and Kanban provider settings stay unchanged. Avoid overlapping model jobs on the single slot. Expect `qwen4-off` in Plan mode and automatic approvals disabled.

With an [existing SSH tunnel](../SETUP.md#one-computer-over-ssh) on port 8094, omit `--jetson`. For example, to keep Short thinking enabled, run the following.

```sh
python3 -B /path/to/Qwen4/chat/cline_session.py
```

It starts a loopback bridge, verifies the fresh API key and the GA1A provider for **Plan and Act**, disables automatic approvals in the temporary profile and starts the interactive CLI in Plan mode. History expires on exit by default. Your normal extension and CLI settings stay separate. Review tool requests and project integrations. Only launch in a trusted working directory.

**Thinking defaults to Short.** Add `--no-thinking` to turn off answer reasoning. The model IDs below provide the same choice in the extension. Both keep the 256-token task check, prompt cache requests, clarification and automatic [private component reuse](CHECK_TASK.md#automatic-component-reuse). The Jetson supplies the active engine optimizations. Both profiles include model-powered Idle review. Experimental decoding modes, test execution and browser notes are separate.

## Save and resume Cline tasks

To continue a project another day, start in its working directory. Choose a new name, do the work, finish pending decisions and exit Cline normally. Wait for the launcher to print the saved task IDs.

```sh
python3 -B /path/to/Qwen4/chat/cline_session.py --save invoices
```

Later, run the following from the **same project directory**.

```sh
python3 -B /path/to/Qwen4/chat/cline_session.py --resume invoices
```

If the save contains multiple tasks, add `--task-id 123` using an ID printed by the launcher. Cline opens that exact task with `--taskId`. A clean exit updates the save. Keep one named session open per folder. Each launch gets a new loopback key and provider profile. Approval settings, pending bridge decisions and in-memory drafts expire. Check current files before acting on old context. Resuming can send earlier messages and file excerpts back to the Jetson and still uses the same context window.

**Saved history is unencrypted.** Only the task index, conversation, UI messages and metadata are retained in an owner-only JSON file at `~/.local/share/qwen4/cline/<project-path-hash>/<name>.json`. This may include private paths, source, tool output and any secrets present in messages. Use encrypted local storage, keep the directory out of sync and source control, and remove the relevant file after closing Cline when you no longer need the save. Use the temporary default for sensitive tasks.

## Returning to a task

For progress you can review independently of Cline history, [save a task checkpoint](PROGRESS.md) between steps. Supply the confirmed goal, rules and current status explicitly. `resume` checks the checkout before returning them. To [prepare a fresh context](#prepare-a-fresh-context), supply current approved source excerpts and review the handoff. Opening a saved Cline conversation remains a separate action.

Keep unrelated questions in a separate task. For example, exit a named session cleanly, use a temporary session for the other question, then resume the named one from the original directory. Restate any decision you depend on and check files that may have changed.

In the [two-file restart test](../quality/cline55/README.md), Cline CLI 2.14.0 displayed the earlier completions locally but omitted their answer markers from resumed API calls. Those calls still contained old file excerpts. Asking “explain that again” may therefore leave the model without the answer you mean. The bridge keeps the request intact.

## Connect from VS Code

For one workstation, start the [SSH tunnel](../SETUP.md#one-computer-over-ssh). In another terminal at the source root run `python3 -B chat/editor.py`. Keep it open. The listener stays on loopback and prints a temporary API key. For multiple devices on a trusted network, start the [HTTPS gateway](LAN.md#start-on-the-jetson) and [verify its public CA certificate](LAN.md#open-the-browser-link) first. The private browser link is for Project Chat only.

| Cline setting | SSH on this computer | LAN gateway |
| --- | --- | --- |
| API Provider | OpenAI Compatible | OpenAI Compatible |
| Base URL | `http://127.0.0.1:8095/ga1a/v1` | `https://<gateway-ip>:8443/ga1a/v1` |
| API Key | Printed editor key | Printed API key, replaced each launch |
| Model ID | `qwen4` for Short thinking or `qwen4-off` | `qwen4` for Short thinking or `qwen4-off` |
| Context window | 32,768 on boost | 32,768 on boost |
| Max output tokens | 3,072 | 3,072 |

Use a private provider profile. If Plan and Act have separate model settings, configure **both** before opening private code. Check any fallback provider, telemetry, MCP integrations and automatic approvals. Keep image and computer use disabled for this text setup. Use Chat Completions with streaming, text input and XML tools. Keep automatic approvals off. The client adds `/chat/completions` itself.

The context limit covers system instructions, tools, history, source and output together. The CLI in our test assumed 128K. Set the actual window wherever the client allows it, or keep sessions short and check usage. Only use 49,152 if the board is running **wide**. The one slot serves one generation at a time.

## Read two files together

**Know the symbol but only suspect which files matter?** Run the [Python caller preview](../index/usage.py) from the GA1A checkout. For example, give it a definition name, explicitly allowed tracked files in the target project and an independent comparison to make.

```sh
python3 -B index/usage.py "$PROJECT" net_fee --allow lib/fees.py lib/invoice.py lib/history.py --task "Check how the invoice uses net_fee."
```

A single unambiguous link can produce a `suggestion`. Inspect both paths and the scope before pasting it. The preview runs locally, keeps the requested files in memory and sends nothing to Cline. Run it again if files change. A lookup may name multiple callers or need more files. Mentions in a question alone never trigger the shortcut.

When you already know which two files you need, start a **fresh Cline task** on `/ga1a/v1` with the command and two relative paths, followed by your question.

```text
/read-pair src/config.py tests/test_config.py Which default does the test expect, and does the code agree?
```

GA1A proposes two XML reads in one reply. Review the paths in Cline before approving. Cline controls permissions, resolves the paths and supplies the results. Check that both files were available before relying on the answer. The bridge does no file I/O and grants no approvals. Use ordinary requests when the second file depends on the first or you want **Check task** to clarify the goal first.

- This shortcut skips Check task and drafting for the opening command. The opening [usage record](#see-what-stopped-a-request) shows `tool_requested` with no generated tokens. Qwen4 sees the original task and the results on the next request. The bridge rechecks the combined context first. Use smaller excerpts in an ordinary request if the files together exceed the limit.
- Use two distinct, space-free paths up to 160 characters each. Each slash-separated component must start with an ASCII letter, digit or underscore. Subsequent characters may also include a dot or hyphen. Absolute paths, hidden files and parent traversal are excluded. The command must reach the bridge literally in the opening Cline task. It is not a bare text API command.
- The [Cline CLI check](../quality/tool_reads/README.md) used a scripted local provider. A separate Jetson trial used simulated tool results. Both result sets are needed to assess this shortcut. Neither measures interactive VS Code approval time.

## Standalone calculations

With an idle **32K** server and model **`qwen4`**, start a fresh Cline task with `/calculate Compute 17 times 6.` The command must reach the bridge as literal text. For a text API client, send the following body to `POST /ga1a/v1/chat/completions` with the usual bearer key. Both streaming and ordinary replies are supported.

```json
{
  "model": "qwen4",
  "max_tokens": 3072,
  "messages": [{"role": "user", "content": "/calculate Compute 17 times 6."}]
}
```

The assistant content is JSON. Cline receives the same record inside a single XML completion. For example, check that `operation` contains `{"op":"calc","expr":"17*6"}` and `result` is `"102"`. The record includes the domain, resolved input references, thinking level and context size. **Check the operation and arguments.** A correct calculation can still use the wrong inputs. See the [seven supported operations](../quality/calculation51/README.md#supported-operations).

Use `/calculate @calc Compute 17 times 6.` to load the arithmetic operation alone. The selector goes first and applies to one request. Omit it to let the model pick from the ordinary menu. For a [single-machine schedule](../quality/calculation51/README.md#single-machine-scheduling), include the job rows, scheduling policy, tie rule and output order. Check the original rows under `inputs.J1` against the completion minutes in alphabetical order.

- Give the full question in the current message, up to 16 KiB. Ordinary text chat can keep earlier turns. Only the latest question goes to the calculator. Cline uses the opening task block only. System defaults, conversation history, attached context, environment details and tool results cannot trigger a calculation or provide its inputs. Finish any pending decision first.
- A complete schedule runs locally with `thinking` set to `Off` and `context` set to zero. For other calculations the command requests one **Full** generation with up to 1,536 thinking tokens inside 3,072 total. Fixed local functions validate and compute the answer. The bridge skips planning, drafting and Idle review for this request. It never executes generated code. The raw `/v1` route stays unchanged.
- Use a single plain text block without XML in the question. Omit custom stop sequences and allow at least 3,072 output tokens. `qwen4-off`, non-32K slots, tool conversations, invalid operations and oversized records fail without a second attempt. Send a separate ordinary question to return to normal chat.

## Changing a request while code is streaming

Cline owns its task history, tool permissions and retries. If the task changes, cancel it, inspect any files already changed and state the new requirements. A cancelled tool call is never a verified prefix. Do not splice partial XML into the next request.

For a custom client with a trusted local validator, the [section reuse example](STREAM_SECTIONS.md) can retain complete, verified sections of a plain text stream. The [device checks](../quality/stream92/README.md) measure that client and check Cline connectivity separately. Ordinary Cline sessions do not call the helper.

## Check context before a long request

**Automatic checks.** The bridge now measures each model request against the active slot before generation, even for short inputs and tool replies. It counts the rendered messages, specialist guidance, tool results and template. If the answer alone cannot fit, GA1A stops before Check task. The planner, any design votes, calculator, draft, shared component and each idle review call must also fit their own window. An optional step can fail independently. The bridge keeps the original messages.

**If you see HTTP 413**, check the reported shortage. Keep the original goal, confirmed rules, progress and outstanding failures in your client. Request a symbol or a range of lines from a large file and narrow tool output. Retry the same task with the smaller result. A correction that fails the size check leaves the question open until expiry. The separate 1 MiB JSON body limit applies before token counting. The bridge never silently trims, increases the context window or starts a new task.

Send the same text request body and editor API key to `POST /ga1a/v1/chat/completions/input_tokens`. The bridge renders the normal answer prompt with local specialist guidance. It asks the running model server to count input tokens and reads the actual slot capacity. It makes no generation call and never removes messages. This example assumes a local bridge and an API key in the environment.

```sh
curl -fsS http://127.0.0.1:8095/ga1a/v1/chat/completions/input_tokens \
  -H "Authorization: Bearer $GA1A_KEY" -H "Content-Type: application/json" \
  -d '{"model":"qwen4","messages":[{"role":"user","content":"Find the shortest path."}]}'
```

`remaining_tokens` is space after the input and `max_output_tokens` reservation, which includes thinking. If `fits` is false, `over_by_tokens` gives the minimum amount to remove before trying again. Keep the original goal, user decisions, current source and unresolved failures. Store a checkpoint separately if needed. The count describes this answer request only. Recount when a tool adds output or a clarification changes the prompt. It excludes any separate planner or review call. Use a fixed profile for counting. Dynamic design votes, calculator requests and pending decision transcripts are unsupported. The bridge returns an error for these instead of giving a misleading estimate.

## Prepare a fresh context

Keep the existing task while it fits. If the next step needs a fresh window, resolve all approvals, tool calls and clarification questions in the old task first. Keep the original history available. A handoff transfers selected information only.

1. Start the [local editor bridge](#connect-from-vs-code). Supply its temporary key through `GA1A_KEY`. Run the [synthetic example](../README.md#try-a-context-handoff) before using project data.
2. Supply the original goal and confirmed rules verbatim. Include verified progress, outstanding blockers and one next step. Use an empty array for no rules. Set `pending` to `false` only when all decisions are resolved.
3. Reread each approved source. Map its name or range to the **current text** in `current`. The command treats names as labels and never opens those files. Include at least one excerpt. Keep the input within 1 MiB. For real work pipe JSON from your client to `python3 -B -m chat.handoff` from the repository root. This avoids putting source into shell history.
4. Review the printed text privately. Check names, source ranges, Cline mentions and embedded instructions before pasting it into a **new task**. If anything changed, rebuild the handoff. Keep tool approvals in Cline.

The [command](handoff.py) uses the authenticated loopback count endpoint on port 8095 with `qwen4` by default. Use `--port` or `--model qwen4-off` to match your bridge. It sends the supplied text for counting and prints the proposed message without generating an answer, reading Cline history or saving a checkpoint. Handle the output as private source. If the count fails or the text cannot fit, check the bridge and narrow the excerpts. The bridge counts Cline’s full request separately after Cline adds instructions and tools.

**For API clients**, the [renewal library](../quality/renew59/README.md) can check completed reads against live, approved sources and suggest when to compact or renew. The command explicitly requests a fresh window. Neither method changes existing conversations automatically.

### Preserve multiline handoffs

Cline CLI 2.14.0 collapsed line breaks and indentation in a new task during the [module planning test](../quality/modules63/README.md). For multiline input, review the ordinary handoff first. Then pass the same reviewed JSON through `python3 -B -m chat.handoff --cline` and use its single line in a new Cline task with the matching GA1A bridge. The output contains private text. Avoid exposing it in shell history or process arguments.

The bridge recognises the opening task only, verifies the text digest and restores the original whitespace before counting, planning and answering. The digest detects accidental changes. It does not authenticate or approve the content. The private line is reversible and may remain in Cline history. Use a text API client for literal Cline task delimiters. Older bridges and the raw endpoint cannot decode this format. Leave `--cline` off for ordinary text handoffs.

## See what stopped a request

**In Cline**, open the private usage and review link printed by the launcher, editor bridge or gateway. **Latest request** shows the outcome and individual model calls, even with idle review off. If Cline has received a tool request, check the approval prompt in Cline. The bridge cannot see a local decision until Cline sends a follow-up.

**In the API**, use the same bearer key. This read makes no model call or change to running work.

```sh
curl -fsS http://127.0.0.1:8095/ga1a/v1/usage \
  -H "Authorization: Bearer $GA1A_KEY" | python3 -m json.tool
```

`requests` lists the latest 16 completion requests started within ten minutes, newest first, for the single-user bridge. Match `id` to the completion ID. A rejected request can have a record without a delivered completion. Each request reports its status and `steps`. The model alias distinguishes Short and Off when the task was accepted. The slot size alone cannot identify a particular runtime build.

| Step fields | How to read them |
| --- | --- |
| `phase`, `status`, `elapsed_ms` | One generation or failed admission. Timing covers the model exchange after counting. Later background steps can appear under the original request. |
| `context_window`, `input_tokens`, `max_output_tokens`, `thinking_tokens` | Active window, rendered input count, output reservation and thinking allowance. The output reservation already includes thinking. |
| `remaining_tokens`, `over_by_tokens` | Spare capacity after reservation or minimum input reduction. Zero for both means an exact fit. |
| `prompt_tokens`, `completion_tokens`, `cached_tokens`, `remaining_after_tokens` | Model-reported input including cache, actual generation, reused input and room after generation. Missing or null values mean unavailable. A planner and an answer are separate requests to the model. Never add their reservations to estimate fit. |

`cutoff` means generation reached its output limit. Check for incomplete code or a partial tool request even if the window has room. `interrupted` means the stream or connection ended unexpectedly. Check the last completed action before retrying. `timeout` and `count_failed` signal an upstream problem. For `busy`, wait for the active request. For `pending`, resolve the original question. A `stale_decision` needs a matching live conversation or a fresh task after expiry. A normal `stop` describes delivery only. Confirm actual changes and run the relevant checks in your client.

The [privacy rules](../PRIVACY.md) cover access to usage and review data. The usage history contains no prompts, source, answers or reasoning. Raw `/v1` traffic and manual input counts stay outside this list.

## Idle review

**On by default** for both GA1A model IDs. Use the updated bridge or gateway with the same `/ga1a/v1` provider settings. Open the **private usage and review link** printed at startup and keep that tab handy. It works alongside the VS Code extension or isolated CLI. The link grants access to the latest warning, which might contain a filename or example value. Keep it private.

1. Three seconds after delivering a complete XML `attempt_completion` result, the bridge asks Qwen to review the task, confirmed decisions, visible actions, supplied tool results and final answer. It skips drafts, partial replies and intermediate tool calls. Both model IDs use Short thinking for review.
2. Qwen probes potential errors across languages and challenges its predictions. The private tab shows 💡 with the evidence and a suggested correction. The standalone bridge and gateway also print a short alert. **Copy question for Cline** prepares a follow-up for you to paste. Nothing is automatically inserted into chat, executed or applied.
3. A new request through the same bridge or gateway stops the review and discards stale results. The panel refreshes about once a second. The bridge sees Cline input only after submission. Review can displace cached context and cause a [short switching delay](../quality/review44/README.md).

A complete result may include a trailing plain-text task checklist. Only the result is reviewed. Incomplete XML does not start a review.

To opt out, pass `--no-idle-review` to `chat/editor.py`, `chat/lan.py` or `chat/cline_session.py`. Browser chat has its own switch. The gateway’s raw `/v1` routes interrupt reviews but never start one. Direct connections to the model port bypass coordination. [Test results](../quality/IDLE_REVIEW.md#cline-and-browser-checks)

**Ongoing file checks** are a separate [Project Chat setting](README.md#project-review). Open the checkout in Project Chat and turn on **Review → Review this project while idle**. Only files shared through Project Chat enter its queue. To follow up in Cline, open **Elaborate → Copy** and paste the warning into your editor.

## How decisions work

The GA1A endpoint selects a workflow from the current Cline task or latest plain text request. Automatic reasoning guidance covers exact text, optimisation and a short reminder for functions described in prose. Start a task with a [reasoning command](README.md#reasoning-specialists) (`/math`, `/algorithm`, `/exact-text`, `/constraints`) or a [design command](README.md#design-specialists) (`/design-critique`, `/frontend`, `/ux-writing`) to choose explicitly. Use `/plain` to skip guidance for one task. For strict entity encoding and CSS declarations the default rules may add only a brief output reminder. The prefix needs to reach the bridge as text. Cline's environment inventory and tool results do not choose a profile. The bridge reapplies the original task's guidance across tool calls until completion. The extra text counts toward the context limit. Approval settings remain yours.

**System prompt defaults for API clients.** To pin a workflow across requests, put one command alone on the first nonblank line of the initial system message. Put your regular instructions below it. For example, start with `/ux-writing` on its own line, then give your product terminology. A leading command on the current task takes precedence over the workflow default. It does not change the priority of system instructions. The bridge preserves the original messages and adds guidance to the task on a copy. Ordinary system text, examples, developer messages and tool output do not activate a workflow. Leave the command line out for automatic selection. A client can intercept slash commands before submission.

For experimental model selection among the three design profiles and general chat only, use `/auto-design` before a task or alone on the first system line. Two small calls classify the task without the system prompt, file inventory or tool results. Only agreement on a specialist adds its guidance. Tasks over 16 KiB and invalid or conflicting choices stay general. Cline tool continuations reuse the latest choice in memory without another vote. A manual task command overrides the system default. The existing Cline review panel remains separate. The editor receives a single answer, with no automatic replacement or tool execution.

The [editor endpoint](editor.py) uses the running Jetson profile, prompt caching, greedy sampling and Short thinking. It adds Check task before a new Cline task. Qwen reads the task block and can use relative filenames from the supplied inventory, with up to 256 thinking tokens. The answer keeps the full system and user messages, file context and XML instructions, with up to 512 thinking tokens within 3,072 total. Later tool results keep the selected answer setting without another planning call. The editor owns the conversation. Browser history, notes, file indexing and command execution stay outside the bridge.

Clear tasks start immediately after checking. On a conflict, look for a Cline follow-up question. A proposed rule starts one draft in gateway memory. Nothing from that draft reaches Cline until you decide.

- Reply **Confirm proposal** exactly to use the draft. If it is still running, the reply waits for completion.
- Reply **Rule: Use the latest matching index on ties.** with your own complete correction to discard the provisional answer. A new request uses the original messages plus the rule and may recheck an independently prepared helper. Include the output format if needed.
- Reply **Cancel** to discard. A question with no proposal requires a rule or cancellation. These choices never authorize a file change or command.

A single decision is available for ten minutes. The client must preserve the original messages, settings and returned assistant question in order. Changed history, missing answers and stale confirmations can cause HTTP 409. An invalid plan blocks generation. Start a fresh task after expiry or restart the helper. Inspect the results even after clarification. Qwen can overlook a conflict.

**Raw fallback** — Restore `http://127.0.0.1:8094/v1` over SSH or `https://<gateway-ip>:8443/v1` on the gateway for native function calls, schemas and client-controlled sampling. That path keeps engine optimizations and skips the editor planner and private drafting. Do not configure automatic fallback to another provider.

## Check it safely

1. Open an empty disposable folder and put `ORCHARD-17` in `fixture.txt`. Leave auto-approval off.
2. Ask “Read only fixture.txt and return its contents. Do not run commands or change files.” Approve just that read if prompted. Check both the tool result and the final text.
3. Next, try a one-line edit on a disposable branch. Review the proposed diff and the test command. Stop after a repeated identical failure with no new evidence. A per-response token limit cannot bound a whole agent session. Use a client deadline or a supervised session.

For a certificate error, make sure the process running the extension trusts the verified public CA. A browser and a Node process can have different trust stores. Restart the client after setting trust, or use the tunnel. Leave TLS verification enabled. For a 401, replace the key after a gateway restart. For a 404, check the single `/v1` suffix and selected protocol. Use the [standalone API check](LAN.md#coding-clients) to isolate the connection.

## What has been tested

[Round 54](../quality/client54/README.md) covers guarded Jetson runs and raw versus assisted requests. The live editor counted context, rejected an oversized task before generation and returned the correct fraction for an explicit calculator request. Default Short produced four complete answers on four saved file results. After a 653-second pause the real CLI reopened its saved task on the Jetson-backed API and answered correctly without a second read. The memory check had blocked immediate resume in a separate run. Neither trial exercises file edits.

The real CLI also sent a fresh `/calculate` command through the temporary HTTPS gateway. The scripted model received one Full request with only the standalone question and calculator instructions. Cline received the computed result and expression. No Idle review followed. A second fixture reopened saved history using a new CLI home, loopback bridge and API key. Cline answered a follow-up with the original file result and made no additional read. These checks used the CLI in scripted mode. Interactive approvals and live model accuracy need separate verification.

[check_cline.py](check_cline.py) uses **Cline CLI 2.14.0**, Caddy, Python and a temporary home on macOS. From this source root run `python3 -B chat/check_cline.py` with both executables on PATH. It creates a temporary certificate, key and synthetic folder. It launches a real CLI client against the loopback gateway and scripts two streamed replies in place of the model. Cline reads one file using its XML tool protocol and returns the marker on the second request. The test checks the API route, model ID, streaming flag, stripped authorization header, returned marker and final completion.

The fixture exercises raw and GA1A routes. Both GA1A profiles verify the Plan and Act provider. The default used a 256-token check followed by two 512-token reply budgets. With `qwen4-off` the same check ran and both answers had thinking disabled. The updated fixture also gives the final marker the wrong YAML format. With Idle review on, the scripted model flagged the mistake after three extra Short calls in either profile. Turning it off removed those calls. An interactive CLI run with a scripted model also asked a real follow-up and kept an independent helper across a typed correction. Separate tests exercise correction, confirmation, stale history, cancellation and hidden provisional tools.

The [Round 40 isolated session](../quality/components40/README.md) verified both Plan and Act configuration, read the exact marker on the live Jetson and reused 11,623 tokens on the follow-up. The live correction pilot used the editor handler with Cline-shaped messages. The actual extension must be configured separately.

In an earlier test on a 16 GB Orin NX, the real Cline CLI through loopback GA1A and a guarded SSH connection asked to read a synthetic file and reported the exact marker. A test filter allowed only that read and completion. The planner took 6.83 s. The first answer processed 11,596 fresh tokens in a 40.19 s request. The follow-up reused 11,605 tokens and took 3.33 s. These are individual request times. The full VS Code extension workflow, general tool reliability, native tools and LAN throughput remain unverified.

In separate live API checks the proposed theme was Birch (76). A simulated Cline correction asking for Cedar and its exact two-digit identifier returned 43. A less specific request for “code” prompted a request for files. One confirmation included unwanted prose. The model can follow a decision and still miss the format. The clarification replies in this test were scripted at the API, separate from the real CLI file read.
