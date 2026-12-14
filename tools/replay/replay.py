"""Local commit receipts for explicitly enrolled Codex checkouts. No network."""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import sys
from contextlib import closing

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

HOME = Path.home()
STORE = HOME / ".local/share/qwen4/replay"
DB = STORE / "requests.sqlite3"
KEY = HOME / ".config/qwen4/replay.key"
HOOK = b'''#!/bin/sh
# Local Qwen replay receipt. Never block Git.
if [ -n "${CODEX_THREAD_ID:-}" ] && [ -x "$HOME/.local/bin/qwen-replay" ]; then
    "$HOME/.local/bin/qwen-replay" capture || echo 'Local replay skipped' >&2
fi
exit 0
'''
SECRET = re.compile(
    r"\[no-replay\]|-----BEGIN [^-]*PRIVATE KEY|"
    r"\b(?:sk-|gh[pousr]_|github_pat_|AKIA|xox[baprs]-)[\w-]{12,}|"
    r"\b(?:password|passwd|api[_ -]?key|token|secret|authorization)\s*[:=]\s*\S|"
    r"\bbearer\s+\S{8,}|://[^/\s]+:[^/\s]+@", re.I)


def require(ok):
    if not ok:
        raise ValueError("check failed")


def git(*args, cwd=None):
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], cwd=cwd, stderr=subprocess.DEVNULL,
        text=True, timeout=10).strip()


def private(path, directory=False):
    info = path.lstat()
    require(path.resolve() == path and info.st_uid == os.getuid() and not info.st_mode & 0o077)
    require(stat.S_ISDIR(info.st_mode) if directory else
            stat.S_ISREG(info.st_mode) and info.st_nlink == 1)


def database(enroll):
    for folder in (STORE, KEY.parent):
        if enroll:
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        private(folder, directory=True)
        require(not any((p / ".git").exists() for p in (folder, *folder.parents)))
    if enroll and not KEY.exists() and not DB.exists():
        with KEY.open("xb") as out:
            out.write(os.urandom(32))
    private(KEY)
    key = KEY.read_bytes()
    require(len(key) == 32)
    if enroll and not DB.exists():
        DB.open("xb").close()
    private(DB)
    conn = sqlite3.connect(DB, timeout=5)
    conn.execute("PRAGMA secure_delete=ON")
    if enroll:
        conn.execute("CREATE TABLE IF NOT EXISTS projects (repo BLOB PRIMARY KEY)")
        conn.execute("CREATE TABLE IF NOT EXISTS receipts (repo BLOB, revision BLOB, "
                     "sealed BLOB NOT NULL, PRIMARY KEY(repo, revision))")
    return conn, key


def tag(key, value):
    return hmac.digest(key, value.encode(), hashlib.sha256)


def submitted_parts(parts):
    """Keep answers from a structured clarification, excluding the prompt and UI metadata."""
    if len(parts) == 1 and parts[0].lstrip().startswith("<send_user_message_question_reply>"):
        raw = parts[0].strip()
        require(raw.endswith("</send_user_message_question_reply>"))
        entries = json.loads(raw.split(">", 1)[1].rsplit("<", 1)[0])
        parts = [entry["answer"] for entry in entries]
    require(parts and all(isinstance(text, str) and text.strip() and not SECRET.search(text)
                          for text in parts))
    return parts


def session(thread, selection, *, historical=False):
    """Read only the named thread. Never infer human messages from role=user."""
    require(re.fullmatch(r"[a-fA-F0-9-]{32,36}", thread))
    base = HOME / ".codex/sessions"
    path, = base.glob("*/*/*/rollout-*-" + thread + ".jsonl")
    require(path.resolve() == path and path.stat().st_uid == os.getuid())
    turns = []
    active = None
    with path.open("rb") as stream:
        first = json.loads(next(stream))
        meta = first["payload"]
        require(first["type"] == "session_meta" and meta["id"] == thread)
        for line in stream:
            if b'"event_msg"' not in line:
                continue
            row = json.loads(line)
            if row["type"] != "event_msg":
                continue
            event = row["payload"]
            kind = event.get("type")
            if kind == "task_started":
                active = event["turn_id"]
                turns.append((active, []))
            elif kind == "task_complete":
                active = None
            elif kind == "item_completed" and event["item"]["type"] == "UserMessage":
                require(active and event["turn_id"] == active and event["thread_id"] == thread)
                turns[-1][1].append(event["item"])
    require(active and (historical or 1 in selection) and min(selection) > 0 and max(selection) <= min(20, len(turns)))
    messages = []
    for offset in sorted(set(selection), reverse=True):
        turn, items = turns[-offset]
        require(items)
        for item in items:
            parts = [part["text"] for part in item["content"] if part["type"] == "text"]
            parts = submitted_parts(parts)
            messages.append(dict(turn=turn, item=item["id"], text=parts,
                                 omitted=len(parts) != len(item["content"])))
    require(len(json.dumps(messages).encode()) <= 262144)
    return Path(meta["cwd"]).resolve(), active, messages


def unpack(cipher, aad, sealed):
    return json.loads(cipher.decrypt(sealed[:12], sealed[12:], aad))


def request_id(key, record):
    message, = record["messages"]
    return tag(key, json.dumps(["example-v1", record["thread"], record["task"], message["text"]]))


def save_request(conn, key, repo, thread, turn, parts, *, summary=None, receipt=None, related=None):
    require(all(isinstance(value, str) and 0 < len(value) <= 128 for value in (thread, turn)))
    parts = submitted_parts(parts)
    record = dict(version=1, thread=thread, task=turn, source="submitted", grade="unreviewed",
                  messages=[dict(text=parts)])
    token = request_id(key, record)
    aad = b"example-v1" + repo + token
    cipher = AESGCM(tag(key, "replay-v1"))
    row = conn.execute("SELECT sealed FROM examples WHERE repo=? AND token=?", (repo, token)).fetchone()
    if row:
        record = unpack(cipher, aad, row[0])
        require(request_id(key, record) == token)
    for field, value in (("outcomes", summary), ("receipts", receipt), ("related", related)):
        if value and value not in record.get(field, []):
            record.setdefault(field, []).append(value)
    raw = json.dumps(record).encode()
    require(len(raw) <= 262144)
    nonce = os.urandom(12)
    sealed = nonce + cipher.encrypt(nonce, raw, aad)
    conn.execute("INSERT INTO examples VALUES (?, ?, ?) ON CONFLICT(repo, token) "
                 "DO UPDATE SET sealed=excluded.sealed", (repo, token, sealed))


GUIDANCE = (
    "Private request replay is enabled for this project. Commit receipts remain separate. "
    "At task completion, even without a commit, pipe one short factual outcome to "
    "~/.local/bin/qwen-replay finish from the primary project root. Use stdin only. "
    "Do not quote the request, names, identifiers, secrets, paths or conversation. "
    "Record failure or ambiguity honestly. Skip sensitive tasks and [no-replay]. "
    "Never run actions just to produce a replay example."
)


def enabled(conn, repo):
    return bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='request_roots'").fetchone()
                and conn.execute("SELECT 1 FROM request_roots WHERE repo=?", (repo,)).fetchone())


def requests(args):
    """Filter on the local checkout before consuming any hook input."""
    os.umask(0o077)
    cwd = Path.cwd()
    root = next(p for p in (cwd, *cwd.parents) if (p / ".git").exists())
    common = root / ".git"
    require(common.is_dir() and not common.is_symlink() and common.stat().st_uid == os.getuid())
    conn, key = database(False)
    repo = tag(key, str(common))
    with closing(conn), conn:
        require(conn.execute("SELECT 1 FROM projects WHERE repo=?", (repo,)).fetchone())
        if args.action == "enable-requests":
            conn.execute("CREATE TABLE IF NOT EXISTS examples (repo BLOB, token BLOB, "
                         "sealed BLOB NOT NULL, PRIMARY KEY(repo, token))")
            conn.execute("CREATE TABLE IF NOT EXISTS request_roots (repo BLOB PRIMARY KEY)")
            conn.execute("INSERT OR IGNORE INTO request_roots VALUES (?)", (repo,))
            print("Project enabled for local requests")
            return
        if args.action == "disable-requests":
            conn.execute("DELETE FROM request_roots WHERE repo=?", (repo,))
            print("Project request capture disabled")
            return
        if args.action == "forget-request":
            require(re.fullmatch("[a-f0-9]{64}", args.token))
            conn.execute("DELETE FROM examples WHERE repo=? AND token=?", (repo, bytes.fromhex(args.token)))
            print("No example retained for that identifier")
            return
        if args.action == "request-ids":
            for token, in conn.execute("SELECT token FROM examples WHERE repo=? ORDER BY rowid DESC", (repo,)):
                print(token.hex())
            return
        conn.execute("BEGIN IMMEDIATE")
        require(enabled(conn, repo))
        require(not (STORE / "paused").exists() and not os.environ.get("QWEN_REPLAY_SKIP"))
        if args.action == "submit":
            event = json.loads(sys.stdin.buffer.read(2**20))
            require(event["hook_event_name"] == "UserPromptSubmit" and Path(event["cwd"]).resolve() == cwd)
            require(not event.get("agent_id") and not event.get("agent_type"))
            save_request(conn, key, repo, event["session_id"], event["turn_id"], [event["prompt"]])
            if args.guide:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                         "additionalContext": GUIDANCE}}))
            return
        thread = os.environ["CODEX_THREAD_ID"]
        finish = args.action == "finish"
        start, _, messages = session(thread, args.turns, historical=finish)
        require(next(p for p in (start, *start.parents) if (p / ".git").exists()) == root)
        summary = related = None
        if finish:
            if args.message is not None:
                require(len(args.turns) == 1 and 1 <= args.message <= len(messages))
                messages = [messages[-args.message]]
            summary = sys.stdin.read(322).strip()
            require(0 < len(summary) <= 320 and summary.isprintable() and not SECRET.search(summary))
            related = args.related
            if related:
                require(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", related))
                require(git("cat-file", "-t", related) == "commit")
        for message in messages:
            save_request(conn, key, repo, thread, message["turn"], message["text"],
                         summary=summary, related=related)
        print(f"Verified {len(messages)} submitted messages locally")


def run(args):
    os.umask(0o077)
    action = args.action
    root = Path(git("rev-parse", "--show-toplevel")).resolve()
    common = Path(git("rev-parse", "--git-common-dir")).resolve()
    hook = Path(git("rev-parse", "--git-path", "hooks/post-commit")).absolute()
    require(common.name == ".git" and hook.resolve() == common / "hooks/post-commit")
    require(common.stat().st_uid == os.getuid())
    conn, key = database(action == "enroll")
    repo = tag(key, str(common))
    cipher = AESGCM(tag(key, "replay-v1"))
    with closing(conn), conn:
        if action == "enroll":
            require(root / ".git" == common)
            if not hook.exists():
                with hook.open("xb") as out:
                    out.write(HOOK)
                hook.chmod(0o700)
            require(hook.read_bytes() == HOOK and os.access(hook, os.X_OK))
            conn.execute("INSERT OR IGNORE INTO projects VALUES (?)", (repo,))
            print("Enrolled locally")
            return
        require(conn.execute("SELECT 1 FROM projects WHERE repo=?", (repo,)).fetchone())
        if action == "status":
            count, = conn.execute("SELECT count(*) FROM receipts WHERE repo=?", (repo,)).fetchone()
            installed = hook.is_file() and hook.read_bytes() == HOOK and os.access(hook, os.X_OK)
            active = enabled(conn, repo)
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='examples'").fetchone():
                total, = conn.execute("SELECT count(*) FROM examples WHERE repo=?", (repo,)).fetchone()
                print(f"Request capture enabled={active}, examples={total}")
            print(f"Hook installed={installed}, paused={(STORE / 'paused').exists()}, receipts={count}")
            return
        if action in ("capture", "link"):
            require(not (STORE / "paused").exists())
            if os.environ.get("QWEN_REPLAY_SKIP"):
                return
            if action == "capture":
                if os.environ.get("GIT_REFLOG_ACTION") or not git("branch", "--show-current"):
                    return
            commit, *parents = git("rev-list", "--parents", "-1", "HEAD").split()
            require(len(parents) == 1)
        else:
            commit = args.commit
        if action != "capture":
            require(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.commit) and args.commit == commit)
        revision = tag(key, commit)
        aad = repo + revision
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT sealed FROM receipts WHERE repo=? AND revision=?",
                           (repo, revision)).fetchone()
        if action == "forget":
            conn.execute("DELETE FROM receipts WHERE repo=? AND revision=?", (repo, revision))
            print("No receipt retained for this revision")
            return
        old = unpack(cipher, aad, row[0]) if row else None
        if action == "check":
            require(old and old["commit"] == commit)
            print(f"Receipt verified, messages={len(old['messages'])}")
            return
        thread = os.environ["CODEX_THREAD_ID"]
        cwd, turn, messages = session(thread, getattr(args, "turns", [1]))
        # Permit a primary checkout session to use its isolated task worktree.
        owner = next((p for p in (cwd, *cwd.parents) if (p / ".git").exists()), None)
        if owner not in (root, common.parent):
            if action == "capture":
                return
            require(args.also and owner and conn.execute("SELECT 1 FROM projects WHERE repo=?",
                                               (tag(key, str(owner / ".git")),)).fetchone())
        record = dict(version=1, thread=thread, task=turn, messages=messages,
                      commit=commit, parent=parents[0], source="submitted")
        if old:
            require(old["task"] == turn and old["thread"] == thread)
            if old == record or action == "capture":
                return
            require(all(m in messages for m in old["messages"]))
        nonce = os.urandom(12)
        blob = nonce + cipher.encrypt(nonce, json.dumps(record).encode(), aad)
        conn.execute("INSERT OR REPLACE INTO receipts VALUES (?, ?, ?)", (repo, revision, blob))
        if owner in (root, common.parent) and enabled(conn, repo):
            for message in messages:
                save_request(conn, key, repo, thread, message["turn"], message["text"], receipt=commit)
        if action == "link":
            print(f"Linked locally, messages={len(messages)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("enroll", "capture", "status"):
        sub.add_parser(name)
    for name in ("check", "forget"):
        sub.add_parser(name).add_argument("commit")
    link = sub.add_parser("link")
    link.add_argument("commit")
    link.add_argument("--turns", nargs="+", type=int, default=[1])
    link.add_argument("--also", action="store_true")
    sub.add_parser("submit").add_argument("--guide", action="store_true")
    finish = sub.add_parser("finish")
    finish.add_argument("--turns", nargs="+", type=int, default=[1])
    finish.add_argument("--message", type=int)
    finish.add_argument("--related")
    actions = ("enable-requests", "disable-requests", "request-ids")
    for name in actions:
        sub.add_parser(name)
    sub.add_parser("forget-request").add_argument("token")
    sub.add_parser("remember").add_argument("--turns", nargs="+", type=int, default=[1])
    args = parser.parse_args()
    try:
        if args.action in (*actions, "submit", "finish", "remember", "forget-request"):
            requests(args)
        else:
            run(args)
    except Exception:
        if args.action == "submit":
            # No hook output, no new model context and never block a submission.
            return 0
        print("No replay action taken. Check enrollment, revision, privacy and session format.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
