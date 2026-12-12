# Choosing context for large codebases

**At 32K, 105 of the 108 filename-matched pairs fit the source budget in the local tokenizer estimate.** This compares with 56 at 8K. Whole repositories remain too large.

Use [Project Chat](../chat/README.md) for browser-based selection on the gateway host or [Cline](../chat/CLINE.md) for editor-managed context.

## Optional manual selection on macOS

Double-click [Project-Context.command](../Project-Context.command), choose a Git project and enter distinctive filename terms. The helper proposes up to five files or excerpts. Check the paths and line ranges. Choosing yes writes a private text file under a new directory in your home folder and opens the file for review. It does not submit anything. Check for credentials, customer information and missing dependencies. Paste the reviewed text into a fresh chat and continue asking questions there. Remove the copy when finished. Code and filenames are fenced so embedded verbs do not select a route. A section containing both fence styles needs a narrower selection.

### Local source estimates

| Category | Pairs | Fit 8K | Fit 16K | Fit 32K | Fit 64K |
| --- | ---: | ---: | ---: | ---: | ---: |
| Inventory | 63 | 44 | 61 | 63 | 63 |
| First game | 8 | 4 | 8 | 8 | 8 |
| Second game | 37 | 8 | 29 | 34 | 36 |
| Total | 108 | 56 | 98 | 105 | 107 |

Reserve 4,096 tokens across all sizes. These figures count ordinary file text locally with [count.mjs](count.mjs). Template, path labels and chat history are outside the count. A single file can still exceed the window. The 64K column is a sizing exercise only.

The helper uses a local copy of the deployed model's token strings and merge rules. The copy is ignored by Git. To refresh from the pinned model run `./fetch_vocab.sh` here. This reads tokenizer data over SSH with no project input. `node count.mjs path/to/review.txt` reads only local text. `python3 -B pairs.py "$PROJECT" --count` counts matched files using an in-memory local pipe. Special tokens, unusual Unicode and very long unbroken strings can differ from the server. The counter charges unrecognized pieces longer than 1,024 bytes at one token per byte to bound work. Budget conservatively.

## Tracked source survey · 2026-12-12

| Project category | Source files | Bytes | Files over 24 KiB | Largest file, bytes |
| --- | ---: | ---: | ---: | ---: |
| Inventory application | 2,290 | 27,841,959 | 270 | 272,247 |
| First game with its engine | 639 | 11,138,077 | 61 | 1,499,508 |
| Second game, application only | 365 | 4,280,996 | 31 | 195,539 |

The [planner](scope.py) reads the Git index and current file sizes. It counts tracked regular files with selected code extensions, including tests and tools. It skips links, submodules, unmerged entries, hidden files and common names for vendor, generated, build, data, documentation, configuration, credentials, assets and archived content. The second game's frozen upstream engine is excluded. These are name-based filters. They can omit relevant files or count bundled code. They cannot certify that a file is safe to share. No project contents or file lists were preserved.

## Filename matching and earlier byte estimate

The [pair survey](pairs.py) found 108 matches among 668 named tests. It considers files under tests whose stems end in test or tests. It matches a non-test file using equal sets of normalized filename terms, preferring an implementation over a header and then the smallest candidate. This favors small and conventionally named modules. It does not check whether the test calls that implementation. The remaining 560 tests are unclassified.

| Category | Matched / named tests | Fit 8K | Fit 16K | Fit 32K | Fit 64K |
| --- | ---: | ---: | ---: | ---: | ---: |
| Inventory | 63 / 527 | 38 | 61 | 63 | 63 |
| First game | 8 / 43 | 4 | 8 | 8 | 8 |
| Second game | 37 / 98 | 4 | 26 | 34 | 36 |
| Total | 108 / 668 | 46 | 95 | 105 | 107 |

For planning, reserve 4,096 tokens for the instructions, conversation, formatting and answer. Assume three source bytes per token. The four resulting byte allowances are 12,288, 36,864, 86,016 and 184,320. This is an illustrative assumption, sensitive to language and formatting. Real prompts should be counted with the deployed tokenizer, including the chat template. Extra dependencies reduce the room for source.

## Local selection prototype

From this directory, pass a Git checkout and a few distinctive keywords. The example below uses an imaginary module. Without a focus query the planner reports aggregate sizes only.

```sh
python3 -B scope.py "$PROJECT"
python3 -B scope.py "$PROJECT" --focus 'card reader' --limit 3 --budget 24576
python3 -B pairs.py "$PROJECT"
python3 -B -m unittest -v test_scope
```

The focus query ranks filenames by overlap, with the directory and extra words breaking ties. It tries to keep both a test and an implementation. Small candidates fit first, then remaining bytes are shared among longer files. For an oversized candidate up to 4 MiB, the planner reads it locally and selects a contiguous line range with the highest sum of per-line term hits. Files with no suitable matching range are omitted. Output is a suggestion with relative paths and inclusive line numbers. It never sends a request or prints source code. The budget covers raw source bytes only. Review each range for relevance, secrets and complete function boundaries before use. The chat interface does not load these files automatically.

### Optional private bundle

After checking the proposed paths, choose a **new file outside any repository** in a private local directory. The bundle includes source text, which may contain secrets or customer information. Review and redact it locally before pasting it into any chat. The tool never sends it to a server.

```sh
python3 -B scope.py "$PROJECT" --focus 'card reader' --limit 3 --budget 24576 \
  --bundle "$HOME/reader-review.txt" --question 'Which caller needs to change?'
```

Only an explicit `--bundle NEW_FILE` writes text. The planner requires `--focus` for export, uses exclusive creation with permissions 0600, and refuses symlinks in the source and destination paths. For another question, use another new file. Changing only `--question` preserves the initial bytes of the bundle if the selected files are unchanged. This makes prefix reuse possible when the chat template and cache permit it. Header and question bytes are extra. Inspect the reported total bundle size and reserve room for history and responses. Clean up the private copies after use.

### Local smoke tests

Three topical queries requested up to three files each. On four budgets per query, all 12 runs returned identical results with reversed input order. Recounting each selected range confirmed every byte cap.

| Category | Three whole files, bytes | Selected under 24 KiB, bytes | Whole files at 12 / 24 / 36 / 84 KiB |
| --- | ---: | ---: | ---: |
| Inventory | 28,344 | 24,576 | 0 / 2 / 3 / 3 |
| First game | 29,620 | 24,576 | 0 / 2 / 3 / 3 |
| Second game | 113,438 | 24,553 | 1 / 1 / 1 / 2 |

These tests cover filtering, determinism and size control. They give no assurance that all necessary evidence is present. Seven synthetic unit tests passed, including bundle privacy, identical prefixes, refusal to overwrite and rejection of links. The export path was exercised on synthetic data only.

## Proposed cross-file model test

Create synthetic modules with an interface, an implementation, a caller and a regression test. Put a changed parameter name in the interface, a stale reference in the caller and a conflicting obsolete example in a distractor. Rotate relevant evidence through the beginning, middle and end. For each supported context compare a compact file selection with a padded full prompt. Ask for the affected symbols and a minimal patch. Score exact symbol identification, complete caller coverage, untouched unrelated code and truncation. Measure cold prompt time and one warm follow-up with an identical source prefix. Record actual template token count, reuse, generated tokens per second, peak temperature and available RAM. Keep private repositories out of benchmark logs.
