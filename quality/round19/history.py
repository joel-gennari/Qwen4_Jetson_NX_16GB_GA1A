"""Small synthetic reductions of three public GA1A maintenance flows.

Both defects in each example are seeded. The commit links document the contracts.
The module boundaries and names here are simplified, and the original programs
were never given these exact changes. This is a transfer check on familiar
behavior, with no production code execution, repository search or live services.
"""

# Source paths are relative to the public repository at the indicated commits.
TASKS = (
    # /blob/56348b6/index/retrieval.py (fragment), /blob/56348b6/index/test_anchors.py
    # /blob/56348b6/project_context/scope.py (render_bundle)
    # Assume precomputed line hit counts, a single requested identifier and a
    # passage with one complete line per candidate. Return excerpt content only.
    (
        "declaration_preview", "A focused preview shows an earlier mention and loses indentation.",
        (
            "anchor_number", "rows, symbol",
            "Each row is [query hit count, declared name or '']. Rows are nonempty with nonnegative counts. "
            "Return the one-based index with most hits. On a positive tie prefer the exact case-sensitive "
            "declaration of the nonempty symbol. Resolve remaining ties by earliest index.",
            "1 + [row[0] for row in rows].index(max(row[0] for row in rows))",
            [([[[1, ""], [1, "ship"]], "ship"], 2), ([[[2, "Go"], [2, "go"], [2, "go"]], "go"], 2)],
            [([[[0, ""], [0, "run"]], "run"], 1), ([[[1, "sell"], [3, ""]], "sell"], 2),
             ([[[2, ""], [2, "Ship"]], "ship"], 1), ([[[1, ""], [2, ""], [2, "run"]], "run"], 3),
             ([[[1, "run"]], "run"], 1)],
        ),
        (
            "excerpt_text", "number, lines",
            "Return the full string at a valid one-based line number. Preserve all whitespace.",
            "lines[number - 1].strip()",
            [([2, ["header", "  def ship():\n"]], "  def ship():\n"), ([1, ["  ", "x"]], "  ")],
            [([1, ["x"]], "x"), ([2, ["x", ""]], ""), ([1, ["\tend\r\n"]], "\tend\r\n"),
             ([2, ["x", "y  ", "z"]], "y  "), ([1, ["  start"]], "  start")],
        ),
        (
            "rows, symbol, lines", "excerpt_text(anchor_number(rows, symbol), lines)",
            [([[[1, ""], [1, "sumTax"]], "sumTax", ["see sumTax", "  def sumTax():\n"]], "  def sumTax():\n"),
             ([[[2, "GO"], [2, "go"]], "go", ["def GO():", "def go():\n"]], "def go():\n")],
            [([[[1, ""], [1, "a"], [1, "a"]], "a", ["see a", " def a():", "other"]], " def a():"),
             ([[[0, ""], [0, "f"]], "f", ["alpha", "beta"]], "alpha"),
             ([[[2, ""], [1, "f"]], "f", ["  call f now\n", "def f()"]], "  call f now\n"),
             ([[[1, "do"]], "do", ["def do():"]], "def do():"),
             ([[[3, ""], [3, "go"]], "go", ["go", "def go()"]], "def go()")],
        ),
    ),
    # /blob/169efbc/chat/thinking.py (select), /blob/169efbc/chat/server.py (Chat.ask)
    # /blob/169efbc/chat/test_server.py (test_thinking_modes, test_budget)
    # Prose classification and tokenization are already done. Exclude manual modes.
    (
        "auto_context", "Automatic effort mishandles hard prompts and rejects exact context fits.",
        (
            "auto_budget", "words, hard, work",
            "Given a nonnegative prose word count and two keyword flags, return 1536 for a hard flag "
            "or at least 100 words. Otherwise return 512 for work or at least 35 words, else 0.",
            "0 if hard else 512 if work or words >= 35 else 0",
            [([10, True, True], 1536), ([100, False, False], 1536)],
            [([34, False, False], 0), ([35, False, False], 512), ([1, True, False], 1536),
             ([99, True, False], 1536), ([99, False, True], 512), ([200, False, True], 1536)],
        ),
        (
            "can_send", "budget, tokens, messages, capacity",
            "Return bool. Add 64 per message and 128 fixed overhead to input tokens. Reserve 3072 "
            "reply tokens for either positive thinking budget or 2048 for zero. An exact fit is allowed.",
            "tokens + 64 * messages + 128 + 2048 + budget < capacity",
            [([512, 100, 1, 3000], False), ([0, 100, 1, 2340], True)],
            [([1536, 100, 1, 3364], True), ([0, 10, 1, 4096], True), ([512, 100, 3, 3491], False),
             ([512, 100, 3, 3492], True), ([0, 0, 1, 2239], False), ([1536, 0, 1, 3263], False)],
        ),
        (
            "words, hard, work, tokens, messages, capacity",
            "can_send(auto_budget(words, hard, work), tokens, messages, capacity)",
            [([100, True, False, 100, 1, 3000], False), ([2, True, False, 100, 1, 3364], True)],
            [([0, False, False, 0, 1, 2240], True), ([10, False, True, 100, 1, 3000], False),
             ([50, True, False, 100, 1, 3000], False), ([110, True, True, 100, 1, 4096], True),
             ([34, False, False, 0, 1, 2200], False)],
        ),
    ),
    # /blob/aaeed1d/memory/project_memory.py (_mentions, recent), /blob/aaeed1d/chat/server.py (Chat.plan)
    # /blob/aaeed1d/memory/test_project_memory.py, /blob/aaeed1d/chat/test_server.py
    # One already framed scoped note, tokenized path-only queries with no punctuation.
    # No persistent store, ranking, byte caps or unscoped notes.
    (
        "scoped_preview", "The preview recalls path suffixes and inserts empty sections into prompts.",
        (
            "path_note", "paths, scope, note",
            "Given query path tokens, return note when a token is exactly scope or './' plus scope. "
            "Scope is a relative path containing a slash. Preserve case, reject longer paths. Else return ''.",
            "note if any(scope in path for path in paths) else ''",
            [([["app/lib/core.py"], "lib/core.py", "A"], ""), ([["lib/core.py.bak"], "lib/core.py", "B"], "")],
            [([["./lib/core.py"], "lib/core.py", "C"], "C"), ([["lib/Core.py"], "lib/core.py", "D"], ""),
             ([[], "lib/core.py", "A"], ""), ([["a", "x/y"], "x/y", "B"], "B"),
             ([["x/y/z"], "x/y", "C"], "")],
        ),
        (
            "compose_turn", "note, source, question",
            "Join nonempty strings in order source, note, question with two newlines between them. "
            "Do not trim whitespace. Question is nonempty.",
            "'\\n\\n'.join([source, note, question])",
            [(["", "abc", "why?"], "abc\n\nwhy?"), (["N", "", "Q"], "N\n\nQ")],
            [(["", "", "Q"], "Q"), (["N", "S", "Q"], "S\n\nN\n\nQ"),
             ([" ", "", "Q"], " \n\nQ"), (["", "S\n", "Q"], "S\n\n\nQ")],
        ),
        (
            "paths, scope, note, source, question", "compose_turn(path_note(paths, scope, note), source, question)",
            [([["x/y.bak"], "x/y", "tip", "", "Q"], "Q"),
             ([["lib/x/y"], "x/y", "tip", "src", "Q"], "src\n\nQ")],
            [([["./lib/a"], "lib/a", "tip", "", "Q"], "tip\n\nQ"),
             ([["lib/a"], "lib/a", "tip", "src", "Q"], "src\n\ntip\n\nQ"),
             ([["lib/a/more"], "lib/a", "tip", "one", "two"], "one\n\ntwo"),
             ([[], "x/y", "hint", "", "why?"], "why?"), ([["x/Y"], "x/y", "hint", " ", "?"], " \n\n?")],
        ),
    ),
)
