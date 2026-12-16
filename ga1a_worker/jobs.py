"""Private queue with short metadata transactions and a separate service lease."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import stat

from . import contracts, recovery, retry


def require(ok, message="Invalid job specification"):
    if not ok:
        raise ValueError(message)


def _ident(value):
    return isinstance(value, str) and re.fullmatch("[A-Za-z0-9_-]{1,64}", value)


def _text(value):
    return isinstance(value, str) and value.strip() and "\0" not in value


def validate(plan):
    """Only explicit inputs, existing targets, declarative checks and earlier dependencies."""
    fields = {"goal", "rules", "steps", "integration"}
    optional = {"schemas", "baseline", "max_tokens", "thinking", "max_retries", "max_attempts"}
    require(isinstance(plan, dict) and fields <= plan.keys() <= fields | optional)
    require(_text(plan["goal"]) and isinstance(plan["rules"], list) and all(map(_text, plan["rules"])))
    require(isinstance(plan["steps"], list) and 1 <= len(plan["steps"]) <= 1024)
    require(len(recovery._json(plan).encode()) <= 2 * recovery.MAX_FILE)
    schemas = plan.get("schemas", {})
    require(isinstance(schemas, dict) and len(schemas) <= 32
            and len(recovery._json(schemas).encode()) <= 65536, "Invalid schema registry")
    for key, spec in schemas.items():
        require(_ident(key))
        contracts.validate(spec)
    tokens, thinking = plan.get("max_tokens", 3072), plan.get("thinking", 512)
    require(type(tokens) is int and type(thinking) is int and 0 <= thinking < tokens <= 16384)
    names, files, targets = set(), set(), set()
    for step in plan["steps"]:
        fields = {"id", "target", "reads", "needs", "work", "checks"}
        options = {"ruff_names", "source_only", "verify", "repeat_thinking", "repair_thinking"}
        require(isinstance(step, dict) and fields <= step.keys() <= fields | options)
        require(_ident(step["id"]) and step["id"] not in names and _text(step["work"]))
        require(_text(step["target"]) and step["target"] not in targets)
        if "ruff_names" in step:
            require(step["ruff_names"] is True and step["target"].endswith(".py"))
        if "source_only" in step:
            require(step["source_only"] is True)
        if "verify" in step:
            require(_ident(step["verify"]), "Invalid verification contract ID")
        if "repair_thinking" in step:
            budget = step["repair_thinking"]
            require("verify" in step and "repeat_thinking" not in step and type(budget) is int
                    and (budget == 0 or thinking < budget < tokens),
                    "Expected zero or a larger verified repair budget below max_tokens")
        if "repeat_thinking" in step:
            budget = step["repeat_thinking"]
            require("verify" in step and type(budget) is int and thinking < budget < tokens,
                    "Expected a larger thinking budget within the verified step's token limit")
        for key in ("needs", "reads"):
            if key == "reads" and step[key] == "dependencies":
                continue
            items = step[key]
            require(isinstance(items, list) and all(map(_text, items)) and len(items) == len(set(items)))
        require(names.issuperset(step["needs"]))
        if step["reads"] != "dependencies":
            require(step["target"] not in step["reads"])
            files.update(step["reads"])
        names.add(step["id"])
        targets.add(step["target"])
    paths = files | targets
    for step in plan["steps"]:
        recovery._validate(step["checks"], paths, schemas)
        require(any(c["path"] == step["target"] for c in step["checks"]), "Missing target check")
    for section in ("baseline", "integration"):
        if section in plan:
            recovery._validate(plan[section], paths, schemas)
    return sorted(paths)


def _new_plan(plan):
    """Resolve defaults once at submission. Never reinterpret a saved approval."""
    if plan.get("thinking", 512) != 0 or plan.get("max_tokens", 3072) < 2048:
        return plan
    steps = [dict(step, repair_thinking=512)
             if "verify" in step and not step.keys() & {"repeat_thinking", "repair_thinking"}
             else step for step in plan["steps"]]
    resolved = dict(plan, steps=steps)
    require(len(recovery._json(resolved).encode()) <= 2 * recovery.MAX_FILE, "Oversized plan")
    return resolved


def _workspace(root, journal, paths, plan):
    # Pin contract IDs, targets and read selections to the journal and approvals.
    # Older consumers cannot reopen a job requiring the host verifier.
    binding = (recovery._hash(recovery._json(plan))
               if any("verify" in step for step in plan["steps"]) else None)
    return recovery.Workspace(root, journal, paths, schemas=plan.get("schemas"), verification=binding)


def parse(raw):
    require(len(raw) <= 2 * recovery.MAX_FILE, "Oversized plan")
    text = raw.decode("utf-8")
    plan = json.loads(text, object_pairs_hook=recovery._unique)
    if isinstance(plan, dict) and "schemas" in plan:
        # Compare against the original decimal spelling before storing a float.
        plan = json.loads(text, object_pairs_hook=recovery._unique, parse_float=contracts.plan_float)
    return plan


class Queue:
    """The state owner is trusted. Never use a shared or project-controlled state root."""

    def __init__(self, path):
        self.root = recovery._absolute(path)
        require(self.root != Path("/") and not any(
            part.casefold() == ".git" for part in self.root.parts))
        require(not any(os.path.lexists(d / ".git") for d in (self.root, *self.root.parents)),
                "State must be outside every checkout")
        # Make missing ancestors without ever following symlinks.
        for d in (*reversed(self.root.parents), self.root):
            if d != Path("/"):
                with recovery._directory(d.parent) as parent:
                    try:
                        os.mkdir(d.name, 0o700, dir_fd=parent)
                    except FileExistsError:
                        pass
        with recovery._directory(self.root) as fd:
            self.identity = recovery._identity(fd)
            self._check(fd)

    def _check(self, fd):
        st = os.fstat(fd)
        require(st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700
                and recovery._identity(fd) == self.identity, "Expected a private state directory")

    @contextmanager
    def locked(self):
        with recovery._directory(self.root) as fd:
            self._check(fd)
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield fd

    @contextmanager
    def lease(self):
        with recovery._directory(self.root) as fd:
            self._check(fd)
            lock = os.open("service.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW |
                           os.O_NONBLOCK, 0o600, dir_fd=fd)
            try:
                st = os.fstat(lock)
                require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == os.getuid())
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise ValueError("This queue already has a worker") from None
                yield
            finally:
                os.close(lock)

    def ids(self, fd):
        return sorted(n[:-4] for n in os.listdir(fd) if re.fullmatch("[0-9a-f]{32}\\.job", n))

    def load(self, fd, key):
        require(re.fullmatch("[0-9a-f]{32}", key), "Invalid job ID")
        raw, mark = recovery._read(fd, key + ".job", 16 * recovery.MAX_FILE)
        data = json.loads(raw, object_pairs_hook=recovery._unique)
        j = data["job"]
        require(mark[2] == 0o600 and j["id"] == key and j["queue"] == self.identity
                and data["checksum"] == recovery._hash(recovery._json(j)), "Invalid job record")
        retry.validate(j["ledger"])
        return j

    def save(self, fd, j):
        data = recovery._json(dict(job=j, checksum=recovery._hash(recovery._json(j))))
        require(len(data.encode()) <= 16 * recovery.MAX_FILE, "Job record too large")
        image = recovery._create(fd, data)
        os.replace(image, j["id"] + ".job", src_dir_fd=fd, dst_dir_fd=fd)
        os.fsync(fd)

    def workspace(self, j):
        journal = self.root / j["id"]
        require(os.path.lexists(journal / "recovery.json"), "Missing workspace journal")
        ws = _workspace(j["workspace"], journal, j["paths"], j["plan"])
        require(ws.scope == j["scope"], "Changed checkout or journal")
        return ws

    def submit(self, workspace, plan, *, allow_read, allow_edits=False):
        require(allow_read is True and type(allow_edits) is bool, "Explicit file access required")
        root = recovery._absolute(workspace)
        require(root != self.root and self.root not in root.parents and root not in self.root.parents)
        paths = validate(plan)
        plan = _new_plan(plan)
        ledger = retry.new_state(plan.get("max_retries", 2), plan.get("max_attempts", 64))
        with self.locked() as fd, recovery._directory(root) as project:
            root_id = recovery._identity(project)
            for other in self.ids(fd):
                record = self.load(fd, other)
                if record["pending"] or record["status"] not in ("cancelled", "complete"):
                    parent = Path(record["workspace"])
                    require(root_id != record["root_id"] and root != parent and root not in parent.parents
                            and parent not in root.parents, "A job already owns this workspace")
            key = secrets.token_hex(16)
            os.mkdir(key, 0o700, dir_fd=fd)
            ws = _workspace(root, self.root / key, paths, plan)
            require(ws.root_id == root_id)
            if "baseline" in plan:
                require(not ws.check(plan["baseline"]), "Baseline checks failed")
            j = dict(id=key, queue=self.identity, root_id=root_id, workspace=str(root),
                     scope=ws.scope, paths=paths, plan=plan, automatic=allow_edits,
                     status="queued", reason="", done=[], satisfied=[], stops={}, usage=[], failed={},
                     ledger=ledger, pending=None, epoch=0)
            self.save(fd, j)
            return summary(j)


def summary(job):
    return {**{k: job[k] for k in ("id", "status", "done", "reason", "usage", "failed", "stops", "satisfied")},
            **({"diagnostics": job["diagnostics"]} if job.get("diagnostics") else {}),
            "attempts": len(job["ledger"]["attempts"]),
            "digest": (job["pending"] or {}).get("digest")}
