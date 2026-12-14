# Privacy and release checks

Treat every tracked file and commit as public. Publishing the source does not grant access to a running Jetson. Keep device installations, credentials, private checkouts, helper data and backups separate. See the [MIT license](LICENSE) and [third-party notices](THIRD_PARTY.md).

| Material | Location and boundary |
| --- | --- |
| Project registration and optional SSH socket setting | Private files under ~/.config/qwen4, outside Git |
| Search indexes, vocabulary and approved notes | `~/.local/share/qwen4` on the helper host (the Jetson or a separate workstation). Paths, word postings and notes can be sensitive. The application does not encrypt them. |
| [Historical replay](HISTORICAL_REPLAY.md#privacy-and-removal) | Opt-in local Git hook. Encrypted user text and revision links live outside Git, with a separate owner-only key. Exclude both from releases, sync and project context. Use `[no-replay]` for sensitive tasks. No automatic model submission. |
| Original diagnostic logs and software archives | Outside this repository. Do not publish these backups. |
| Preview and workload benchmark | Read the checkout on the helper host. LAN Preview sends the question to that host and returns excerpts and notes to the browser. No model submission. Inspect source excerpts before sending. |
| Send | Submits selected code, question, conversation and recalled notes to your Jetson over loopback or an SSH tunnel. Protect device logs and backups separately. |
| [Project files](chat/README.md#local-folders) | Folder selection and View stay in the browser. Preview sends selected text and relative names to the helper. Send includes them in the model conversation, which may be reviewed. Disconnecting a folder leaves earlier context intact. New project and Create AGENTS.md are explicit local writes. No browser files are added to the Git review queue or saved as project notes automatically. |
| [Show preview](chat/README.md#html-preview) | The browser runs a chosen HTML block in a script-enabled sandbox. Approving a supported CDN permits requests to its Three.js files, which expose connection details and requested URLs to that service. Avoid previewing sensitive or untrusted material. No chat key, conversation history or folder handle is passed to the frame. |
| [Idle review](chat/README.md#idle-review) | The helper keeps one job in memory for up to ten minutes. An owner-only temporary file holds an opaque ID, fingerprint, type and expiry. By default the Jetson receives the approved conversation, selected context, task plan, final answer and visible evidence again for automatic review. No hidden reasoning, unsent inputs or discarded drafts are used. Normal chat history and model logging still apply. |
| [Project review](chat/README.md#project-review) | Opting in allows the helper to reread shared tracked files and send current excerpts, including later edits, to the Jetson while idle. Project settings, paths, warning lines, short source quotes, checkpoints and findings persist unencrypted under `~/.local/share/qwen4/reviews`. Anyone with the browser link can see them. The queue excludes raw chat transcripts, hidden reasoning and drafts. Use **Clear and stop** to delete that checkout’s queue and report. |
| [LAN access](chat/LAN.md) | Anyone with the browser link can use the shared chat and any enabled project. The API key permits separate model requests. Protect both, the terminal, browser storage and the private CA keys. No credentials belong in Git. |
| [Cline review](chat/CLINE.md#idle-review) | The bridge sends the latest task, confirmed decisions, supplied tool results, visible actions and final answer back to the configured Jetson for review. The private panel key in tab storage grants access to the latest warning, which can include source quotes, example values or paths. Protect the link. Findings expire on a new request, timeout or shutdown. Clipboard access requires a click. |
| [Saved Cline tasks](chat/CLINE.md#save-and-resume-cline-tasks) | Opt-in, owner-only, unencrypted records under `~/.local/share/qwen4/cline` on the client computer. Includes project path, messages, commands, tool results and file excerpts. The launcher recreates settings and the bridge key on every launch. |
| [Claude Code file sessions](chat/CLAUDE_CODE.md) | Temporary by default. Named sessions retain unencrypted client history including the selected file and questions under `~/.local/share/qwen4/claude-code`. Resume requires the same project, file and contents. Keep both kinds of session out of Git. |
| Editor and API clients | Each client chooses what to transmit, store or run. Review permissions, telemetry and remote providers before using private code. |
| Benchmark answers | Synthetic programming problems and public inputs. Treat generated code as untrusted. Use the dedicated restricted grader only for reviewed test functions. |

## Optional submission history

[Request capture](HISTORICAL_REPLAY.md#optional-request-history) requires explicit project enablement. The user-level submission hook runs only after Codex trust. It filters by project before reading stdin. It can record questions even if no Git change occurs. Keep outcomes brief and separate from the prompt. Requests, summaries and optional revision references use the encrypted local store. The push guard checks retained text even after capture is disabled. Erasure requires deleting both any request entry and separate commit receipts. Use `[no-replay]` before submission for sensitive work.

## Derived replay data

Use the [private analysis workspace](HISTORICAL_REPLAY.md#private-analysis-workspace) for all reports and intermediate text, including summaries and model outputs. Do not save them under the checkout, in Git notes, fixtures or issue descriptions. Review even aggregates for rare categories and identifiable combinations. Release only explicitly approved totals. Use synthetic examples for public explanations.

## Before sharing

On a protected checkout, verify `~/.local/bin/qwen-replay guard-status` first. Treat an absent or failing guard as a stop for publication involving private analysis. The hook applies an installed copy of the release scanner to outgoing Git objects. Put sensitive names, account labels and distinctive short phrases in the private exclusion file below. Check diffs for paraphrases and contextual clues even after a successful scan. A historical match on a new branch may need manual investigation.

1. Inspect staged files, generated answers and diffs manually. Check future history for identifying author details and secrets. Exclude local checkout mappings, credentials, chat exports, raw logs, signed download links, proprietary source, model payloads and binaries.
2. Optionally list private strings, one per line, in `~/.config/qwen4/exclude-terms`. Keep it outside Git. Run `python3 -B tools/audit.py --history` from the root. It reads staged objects, historical files and raw commit records reachable from HEAD, checks result hashes and flags common identifiers, credentials, paths, binaries and network addresses without printing matched text. The synthetic tests include dummy identifiers.
3. Run `git diff --cached --check`. Verify that new results describe public or synthetic workloads. Keep private application measurements aggregated. No scanner can reliably recognize every secret or proprietary code fragment.
4. Confirm rights for the code, third-party components and any added assets. Verify the project license and retain upstream notices before publication. No model weights or compiled runtime are distributed here.
5. Run `git archive --format=zip --prefix=Qwen4_Jetson_NX_16GB_GA1A/ -o ../Qwen4_Jetson_NX_16GB_GA1A-release.zip HEAD` to export a clean archive outside the checkout. Inspect it before publication. Nothing is published automatically.
