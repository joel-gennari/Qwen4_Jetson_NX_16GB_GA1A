# Private project memory on the Mac

Save short decisions, constraints and terminology that you want to carry into a new conversation. Each project has its own set of notes. The module records only notes you explicitly save, their optional type, identifiers and UTC timestamps. It never monitors chat, reads source files or sends requests. The ordinary browser chat has no direct access to local memory. Notes reach a model only if you include them in a prompt, manually or through the project helper.

## Suggested project notes

[Project Chat](../chat/README.md) can offer a note when you state a convention in a message. For example, “Order IDs must be unique. Can you review this function?” yields “Order IDs must be unique.” Review each suggestion before approving it. Only a deliberate save persists a note. This makes the rule available for later requests in this checkout. Model weights stay unchanged.

The local English rules recognize phrases such as “We decided”, “Always”, and “must”. They skip common questions, temporary requests, quotes and fenced code. Common sensitive markers or an explicit request to avoid saving suppress suggestions for the whole turn. This filter is fallible and can miss sensitive text or valid rules. It does not redact the question sent to the Jetson. Keep private data out of prompts and notes.

## From the checkout

Set `PROJECT` to the same project root used for code retrieval. The first command asks for one line. Type something like “Reserve counts are stored in whole units.” Input is read from the terminal or a pipe, so note text need not appear in the shell command history.

```sh
PROJECT="$HOME/Desktop/ExampleProject"
python3 -B memory/project_memory.py "$PROJECT" remember
python3 -B memory/project_memory.py "$PROJECT" list
python3 -B memory/project_memory.py "$PROJECT" recall 'reserve calculation'
```

The list is JSON in newest-first order. To remove one entry, copy its full ID from the list. To remove all saved notes for that root, use the final command. Both operations change the local store immediately. They cannot retract copies already included in chats, exported files or backups.

```sh
python3 -B memory/project_memory.py "$PROJECT" forget FULL_NOTE_ID
python3 -B memory/project_memory.py "$PROJECT" clear --yes
```

## Approved decisions and fixes

Use the type menu before saving or run `python3 -B memory/project_memory.py "$PROJECT" remember --kind decision` for an architectural rule. Use `--kind fix` for a solution you have tested. Include a symptom or identifier, for example “LeaseTimer must reset after the retry completes.” The tool relies on your review. It does not infer success from a model reply. Saving the same text again updates its type and date.

## Integration

Add this directory to Python's import path. Call `project_memory.remember(root, text, kind='note')` only for a deliberate save. A note can be up to 512 UTF-8 bytes after whitespace normalization. Saving an exact duplicate refreshes its date and position. The limit is 512 notes per project. Remove obsolete entries to make room. Keep passwords, API keys, customer records, private source and precise multiline code out of notes. Manual saves do not screen for secrets.

Call `project_memory.suggest(question, existing=())` with the raw user message only. Exclude model output, files and prior turns. Supply existing note strings to suppress duplicates. It returns up to two suggestions in input order, each at most 240 characters and 512 UTF-8 bytes. The function performs no storage or network operations.

Call `project_memory.recent(root, query, budget=3600)` for a complete prompt block or the empty string. The byte allowance includes the heading and fences. The module counts distinct keyword matches, including parts of camelCase and snake_case identifiers. Decisions win ties, followed by recency. Ordinary notes and decisions can fill unused space without a keyword match. Verified fixes require at least one shared keyword. Existing untyped notes remain ordinary notes. Oversized notes are skipped whole. Nothing records the query. Pass the value **after unchanged source and before the question**, separated by newlines. Its own fences keep action words out of the English automatic router. Treat remembered text as fallible context. Check it against current code before relying on it.

`list_notes(root)` returns records with `id`, `text` and `saved`, plus optional `kind` for decisions and fixes. `forget(root, note_id)` returns whether the ID existed and `clear(root)` returns the number removed.

## Storage and checks

Files are plain JSON under `~/.local/share/qwen4/memory/` with directory permissions 0700 and file permissions 0600. They are readable by the account and may be included in backups. Existing unsafe permissions or links are refused. Reads alone create no directories or files. Writers use a shared directory lock, private temporary files and atomic replacement.

Project identity uses the resolved absolute path and the directory's inode number. Aliases to the same root share notes. Different checkouts have separate stores. Moving or recreating the root usually gives it a different identity. Clear notes before retiring a project or list them before moving and re-enter the relevant ones in the new checkout.

Run `python3 -B -m unittest discover -s memory -v`. Ten tests passed with temporary home directories, including independent processes, six concurrent writers, duplicate and budget handling, stale project paths, scoped deletion, permission and link checks, and recovery from a failed replacement. Six additional tests cover suggestions, duplicate suppression, temporary requests, pasted code, sensitive markers and explicit approval. No real memory store was used.
