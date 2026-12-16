# Work from your project folder

Open a terminal **on your computer** in a project you trust. With the [workstation launcher](#install-the-workstation-launcher) installed, run

```sh
ga1a
```

Check the **Folder** line. You can ask for a poem, inspect files, approve a change and go back to chatting at the same prompt. Ordinary chat skips project search. Starting in an empty folder works too. The launcher keeps your home folder, its parents, drive roots and the top level of Desktop, Documents and Downloads in chat only. Use `ga1a .` to choose a specific project folder explicitly. A project cannot be a drive root, your home or an ancestor of your home.

The client stays inside the directory where you launched it. It never climbs to a parent repository. Start in a smaller subfolder to narrow the search.

## Ask in plain language

- “Update the current AGENTS.md to say we run staging checks on Monday.”
- “Change the heading in the main HTML file to Welcome aboard.”
- “Why does the reset button disappear on the account page?” Then “Fix the rule in src/styles/forms.css.”

1. **Ask.** Press Enter on a file question. GA1A looks for names, symbols and related text locally. It can follow two levels of common web imports. It offers root `AGENTS.md` as guidance when available.
2. **Share.** Check the suggested relative paths and line ranges. Type `v` to inspect the text and recent conversation. Type `y` to send or press Enter to cancel. If the Jetson requests a further read or search, review the combined selection again. For a question with no selected text or history, Enter sends the question directly.
3. **Review.** For a change, start with an edit verb such as “Update” or “Fix”. Check the proposed diff. At **Save this change to …? [y/N]**, type `y` to save or press Enter to discard. A successful save prints the file and its backup path. If a shared file has changed, ask again with the latest version.

Use `/files` to list eligible files. The launcher uses the wording of your request to choose between conversation and project work. If it misses your intent, use `/project` followed by the request. Use `/find reset` or `/open src/styles/forms.css` to look around locally. Use forward slashes even on Windows. `/new` clears the conversation and current file selection. `/help` shows examples. `/exit` leaves the project.

[Live typing and HTML export](LIVE.md) work in the same session. Live mode sends unfinished text over SSH, including partial messages that might later become project questions. Type `/live off` before sensitive input. The launcher never adds file contents to previews. Folder work waits for submission and returns complete replies. To leave file access out entirely, start `ga1a chat`.

## Install the workstation launcher

Use a trusted checkout of the current main branch on your workstation. The 1.13.0 release predates this client. The [headless Jetson](../SETUP.md#install-the-owner-tools) can stay on 1.13.0. Check that `ssh jetson` reaches your verified device and that key-based login works without interaction. One SSH session runs a [temporary helper](desktop_peer.py) with the installed Jetson terminal and preview libraries. The workstation [renders the prompt](desktop.py), searches the folder and owns all local saves. The helper receives text over SSH and exits with the session. No Cline, mounted drive, inbound workstation service or extra port is necessary.

With Python 3.10+ and OpenSSH installed, run the following from the trusted GA1A source checkout on macOS or Linux.

```sh
python3 -IB tools/install_desktop.py
```

On Windows use Windows Terminal with the Python launcher and Windows OpenSSH client.

```powershell
py -3 -IB tools\install_desktop.py
```

Add the printed directory to your user PATH if needed and reopen your terminal. The [installer](../tools/install_desktop.py) writes a self-contained Python application in `~/.local/bin` plus a command wrapper on Windows. If an older desktop launcher exists, inspect it and keep a copy before adding `--replace`. Install only on the computer where you edit files. The Jetson has its own owner command at the same location. To uninstall, remove only the workstation files installed above and restore your previous launcher if applicable.

## Boundaries

- The [project client](project.py) keeps file questions and responses separate from ordinary chat history. It sends approved excerpts with relative paths, the request and up to three recent exchanges kept in memory. Each additional request resends that context. It allows three follow-up searches or reads per turn, six excerpts and 20,000 bytes of source text. Large projects may need a narrower question. The model can miss dependencies or propose the wrong fix.
- The [local reader](workspace.py) searches supported UTF-8 text up to 256 KiB per file, 4,000 files and 24 MiB per search. It skips links, nested repositories, dotfiles, common generated directories and sensitive names. It approximates positive `.gitignore` patterns within the chosen folder only. Check selections for confidential data including untracked files. See [privacy](../PRIVACY.md).
- Each edit replaces one unique block of reviewed text in one existing file. GA1A checks for stale inputs and saves the original bytes to `~/.local/state/ga1a-project/backups/`. To undo, compare the printed backup with the current file, then copy it back if appropriate. Backups are unencrypted and persist after exit. Avoid concurrent writers. Replacement preserves consistent line endings, UTF-8 BOM and ordinary POSIX permissions. Custom ACLs and extended attributes may change.
- Project mode never runs project commands, builds or tests. Review and test the change yourself. For explicitly planned multi-step jobs see the [worker](../ga1a_worker/README.md).

## Verification

From a source checkout run `python3 -B -m unittest ga1a_os.test_unified ga1a_os.test_project ga1a_os.test_workspace`. The [first file checks](../JOURNAL.md#17-december-2026--workstation-project-mode) and [unified prompt checks](../jetson/speed95/README.md) used disposable projects. The Mac ran live SSH sessions. Linux ran local tests. Windows has a wrapper and a submitted-text fallback. Native Windows launch, SSH and file handling remain unverified.

Six requests in each cell below used the same three prompts in both orders. Times start at Enter, after connection. The longer poem could keep streaming after the first word.

| Terminal | Immediate send, first word | Immediate send, complete | 750 ms pause, first word | 750 ms pause, complete |
| --- | ---: | ---: | ---: | ---: |
| Chat only | 338 ms | 623 ms | 47 ms | 86 ms |
| Chat and project | 349 ms | 602 ms | 29 ms | 50 ms |

These are rounded medians on one Mac and one Jetson. Small differences varied with order. Opening a file, checking source and waiting for approval take additional time. No files or search results were attached to these chat requests.
