# Work from your project folder

Open a terminal **on your computer** in a project you trust. With the [workstation launcher](#install-the-workstation-launcher) installed, run

```sh
ga1a
```

Look for **GA1A OS / Project** and check the folder printed beneath it. GA1A recognises common source folders and Git checkouts. Use `ga1a .` to explicitly choose this directory. It never climbs to a parent repository. Start in a small subfolder if you only want to work there.

## Ask in plain language

- “Update the current AGENTS.md to say we run staging checks on Monday.”
- “Change the heading in the main HTML file to Welcome aboard.”
- “Why does the reset button disappear on the account page?” Then “Fix the rule in src/styles/forms.css.”

1. **Ask.** Press Enter. GA1A looks for names, symbols and related text locally. It can follow two levels of common web imports. It offers root `AGENTS.md` as guidance when available.
2. **Share.** Check the suggested relative paths and line ranges. Type `v` to inspect the text and recent conversation. Type `y` to send or press Enter to cancel. If the Jetson requests a further read or search, review the combined selection again. For a question with no selected text or history, Enter sends the question directly.
3. **Review.** For a change, start with an edit verb such as “Update” or “Fix”. Check the proposed diff. Type `y` to save or press Enter to discard. A successful save prints the file and its backup path. If a shared file has changed, ask again with the latest version.

Use `/find reset` or `/open src/styles/forms.css` to look around locally. Use forward slashes even on Windows. `/new` clears the conversation and current file selection. `/help` shows examples. `/exit` leaves the project.

For [live typing and HTML export](LIVE.md), start `ga1a chat` instead. Project requests wait for submission and return complete replies. Project files stay out of live typing.

## Install the workstation launcher

Use a trusted checkout of the current main branch on your workstation. The 1.13.0 release predates this client. The [headless Jetson](../SETUP.md#install-the-owner-tools) can stay on 1.13.0. Check that `ssh jetson` reaches your verified device and that key-based login works without interaction. Project questions use the existing Jetson owner command `ga1a ask` over SSH. No Cline, mounted drive, inbound workstation service or extra port is necessary.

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

- The [client](project.py) sends approved excerpts with relative paths, the request and up to three recent exchanges kept in memory. Each additional request resends that context. It allows three follow-up searches or reads per turn, six excerpts and 20,000 bytes of source text. Large projects may need a narrower question. The model can miss dependencies or propose the wrong fix.
- The [local reader](workspace.py) searches supported UTF-8 text up to 256 KiB per file, 4,000 files and 24 MiB per search. It skips links, nested repositories, dotfiles, common generated directories and sensitive names. It approximates positive `.gitignore` patterns within the chosen folder only. Check selections for confidential data including untracked files. See [privacy](../PRIVACY.md).
- Each edit replaces one unique block of reviewed text in one existing file. GA1A checks for stale inputs and saves the original bytes to `~/.local/state/ga1a-project/backups/`. To undo, compare the printed backup with the current file, then copy it back if appropriate. Backups are unencrypted and persist after exit. Avoid concurrent writers. Replacement preserves consistent line endings, UTF-8 BOM and ordinary POSIX permissions. Custom ACLs and extended attributes may change.
- Project mode never runs project commands, builds or tests. Review and test the change yourself. For explicitly planned multi-step jobs see the [worker](../ga1a_worker/README.md).

## Verification

From a source checkout run `python3 -B -m unittest ga1a_os.test_project ga1a_os.test_workspace`. The [Mac and Jetson checks](../JOURNAL.md#17-december-2026--workstation-project-mode) used disposable sources. Linux passed the client tests and a temporary installation. Native Windows behaviour remains unverified.
