# Privacy and release checks

This standalone repository starts with new Git history and a generic snapshot identity. The GitHub copy is private. For distribution, share a reviewed tracked archive. Keep working directories, Git metadata, device installations and local backups private.

| Material | Location and boundary |
| --- | --- |
| Project registration and optional SSH socket setting | Private files under ~/.config/qwen4, outside Git |
| Search indexes, vocabulary and approved notes | `~/.local/share/qwen4` on the helper host (Mac by default, optionally the Jetson). Paths, word postings and notes can be sensitive. The application does not encrypt them. |
| Original diagnostic logs and software archives | Outside this repository. Do not publish these backups. |
| Preview and workload benchmark | Read the checkout on the helper host. LAN Preview sends the question to that host and returns excerpts and notes to the browser. No model submission. Inspect source excerpts before sending. |
| Send | Submits selected code, question, conversation and recalled notes to your Jetson over loopback or an SSH tunnel. Protect device logs and backups separately. |
| [LAN access](chat/LAN.md) | Anyone with the browser link can use the shared chat and any enabled project. The API key permits separate model requests. Protect both, the terminal, browser storage and the private CA keys. No credentials belong in Git. |
| Editor and API clients | Each client chooses what to transmit, store or run. Review permissions, telemetry and remote providers before using private code. |
| Benchmark answers | Synthetic programming problems and public inputs. Treat generated code as untrusted. Use the dedicated restricted grader only for reviewed test functions. |

## Before sharing

1. Inspect staged files, generated answers and diffs manually. Check future history for identifying author details and secrets. Exclude local checkout mappings, credentials, chat exports, raw logs, signed download links, proprietary source, model payloads and binaries.
2. Optionally list private strings, one per line, in `~/.config/qwen4/exclude-terms`. Keep it outside Git. Run `python3 -B tools/audit.py --history` from the root. It reads staged objects, historical files and raw commit records reachable from HEAD, checks result hashes and flags common identifiers, credentials, paths, binaries and network addresses without printing matched text. The synthetic tests include dummy identifiers.
3. Run `git diff --cached --check`. Verify that new results describe public or synthetic workloads. Keep private application measurements aggregated. No scanner can reliably recognize every secret or proprietary code fragment.
4. Confirm rights for the code, third-party components and any added assets. Choose a project license before public release. No model weights or compiled runtime are distributed here.
5. Run `git archive --format=zip --prefix=Qwen4/ -o ../Qwen4-release.zip HEAD` to export a clean archive outside the checkout. Inspect it before publication. Nothing is published automatically.
