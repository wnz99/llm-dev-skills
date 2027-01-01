"""Guarded local cleanup of exact merged GitHub PR heads. JSON interface version 1."""

import argparse
from contextlib import contextmanager, ExitStack
from datetime import date, datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import quote, urlencode

import cleanup


TOPICS = {"feature", "feat", "fix", "bugfix", "hotfix", "docs", "doc", "chore",
          "refactor", "test", "perf", "build", "ci", "style"}
LONG_LIVED = {"main", "master", "develop", "dev", "staging", "stage", "trunk",
              "stable", "prod", "production", "release"}
NAMESPACES = {"release", "releases", "support", "maintenance"}
BASES = {"develop", "staging", "main"}
OID = re.compile(r"[0-9a-f]{40}")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
MAX_BYTES = 2 * 1024 * 1024
NEXT = {
    "owner": "The owner must claim this exact ref, inspect ongoing users and flow state, then release it from outside the target.",
    "current": "Leave the target checkout, release as its recorded owner from a retained checkout, then retry and verify removal.",
    "flow": "Finalize or repair the authoritative feature flow through its coordinator, then release and retry.",
    "data": "Preserve local data and unique history; resolve the blocker before releasing and retrying.",
    "provider": "Restore complete GitHub identity, protection and exact merge evidence, then retry.",
    "changed": "State changed or is uncertain; inspect it again and publish a fresh owner claim/release when safe.",
    "busy": "Another cleanup or owner transition holds the lock; retry on the next startup.",
}


class Deferred(Exception):
    def __init__(self, guard, reason, *, recovery_required=True):
        self.guard, self.reason = guard, reason
        self.recovery_required = recovery_required
        super().__init__(reason)


def require(condition, guard, reason, *, recovery_required=True):
    if not condition:
        raise Deferred(guard, reason, recovery_required=recovery_required)


def exact_oid(value):
    require(isinstance(value, str) and OID.fullmatch(value), "provider", "Missing full Git object ID")
    return value


def regular(path, private=False):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid(), "changed", "Unsafe state/lock file")
    if private:
        require(not info.st_mode & 0o077, "changed", "Private coordination file has broad permissions")
    return info


def read_json(path, with_bytes=False):
    regular(path)
    require(path.stat().st_size <= MAX_BYTES, "changed", "JSON inventory exceeds budget")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "changed", "Duplicate JSON field")
            result[key] = value
        return result
    raw = path.read_bytes()
    require(len(raw) <= MAX_BYTES, "changed", "JSON inventory exceeds budget")
    data = json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: require(False, "changed", "Invalid JSON constant"))
    return (data, raw) if with_bytes else data


def no_symlinks(path):
    require(not any(p.is_symlink() for p in (path, *path.parents)), "changed", "Symlinked path is protected")


class Commands:
    """One bounded operation budget; diagnostics never include subprocess output."""
    def __init__(self, seconds=25):
        self.deadline = time.monotonic() + seconds
        self.lookups = 0

    def run(self, argv, cwd=None, input_text=None, check=True):
        remaining = self.deadline - time.monotonic()
        require(remaining > 0, "changed", "Command time budget exhausted")
        env = {k: v for k, v in os.environ.items()
               if not k.startswith("GIT_") and k not in {"GH_REPO", "GH_HOST", "GH_DEBUG"}}
        env.update({"GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1", "LC_ALL": "C"})
        try:
            result = subprocess.run(argv, cwd=cwd, env=env, input=input_text,
                                    capture_output=True, text=True, timeout=min(4, remaining))
        except (OSError, subprocess.TimeoutExpired):
            raise Deferred("changed", "Required command unavailable or timed out") from None
        require(len(result.stdout) <= MAX_BYTES and len(result.stderr) <= MAX_BYTES,
                "changed", "Command output exceeds budget")
        require(not check or result.returncode == 0, "changed", "Required command failed; preserve candidate")
        return result

    def git(self, repo, *args, **kwargs):
        return self.run(["git", "--no-optional-locks", "-c", "core.fsmonitor=false",
                         "-C", str(repo), *args], **kwargs)

    def api(self, endpoint, graphql=False):
        self.lookups += 1
        require(self.lookups <= 60, "provider", "Provider query budget exhausted")
        args = ["gh", "api", "--hostname", "github.com", "-H", "X-GitHub-Api-Version: 2022-11-28"]
        if graphql:
            args += ["graphql", "-f", "query=" + endpoint]
        else:
            args += ["--method", "GET", endpoint]
        result = self.run(args, check=False)
        require(result.returncode == 0, "provider", "GitHub evidence unavailable; check gh authentication/API access")
        try:
            data = json.loads(result.stdout)
        except ValueError:
            raise Deferred("provider", "Malformed GitHub response") from None
        require(isinstance(data, (dict, list)), "provider", "Incomplete GitHub response")
        if isinstance(data, dict):
            require(not data.get("errors"), "provider", "Incomplete GitHub response")
        return data


def remote_repository(value):
    patterns = [r"https://github\.com/([^/?#]+/[^/?#]+)",
                r"git@github\.com:([^/?#]+/[^/?#]+)",
                r"ssh://git@github\.com/([^/?#]+/[^/?#]+)"]
    for pattern in patterns:
        match = re.fullmatch(pattern, value)
        if match:
            name = match[1].removesuffix(".git")
            require(REPOSITORY.fullmatch(name) and all(p not in {".", ".."} for p in name.split("/")),
                    "provider", "Invalid GitHub remote identity")
            return name.lower()
    raise Deferred("provider", "Unsupported or ambiguous GitHub remote URL")


class Repository:
    def __init__(self, path, commands):
        self.commands = commands
        self.repo = Path(commands.git(path, "rev-parse", "--show-toplevel").stdout.strip()).resolve()
        common = commands.git(self.repo, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
        self.common = Path(common)
        no_symlinks(self.common)
        require(self.common.name == ".git" and self.common.is_dir(), "changed", "Permanent checkout cannot be resolved")
        self.primary = self.common.parent
        trees = self.trees()
        require(trees and trees[0].get("worktree") == str(self.primary)
                and commands.git(self.primary, "rev-parse", "--show-toplevel").stdout.strip() == str(self.primary),
                "changed", "Permanent checkout is ambiguous")
        no_symlinks(self.primary)
        self.identity = [str(self.common), self.common.stat().st_dev, self.common.stat().st_ino]
        self.state = None

    def git(self, *args, repo=None, **kwargs):
        return self.commands.git(repo or self.repo, *args, **kwargs)

    def trees(self):
        trees = cleanup.worktrees(self.repo, self.commands.git)
        require(len(trees) <= 256, "changed", "Worktree inventory exceeds budget")
        paths = [t.get("worktree") for t in trees]
        require(len(paths) == len(set(paths)), "changed", "Ambiguous worktree registrations")
        return trees

    def refs(self):
        rows = self.git("for-each-ref", "--format=%(refname)%09%(objectname)%09%(symref)", "refs/heads").stdout.splitlines()
        require(len(rows) <= 4096, "changed", "Local branch inventory exceeds budget")
        result = {}
        for row in rows:
            ref, tip, symbolic = row.split("\t")
            if ref.startswith("refs/heads/") and not symbolic:
                result[ref] = exact_oid(tip)
        return result

    def snapshot(self, ref, tip):
        no_symlinks(self.common)
        require([str(self.common), self.common.stat().st_dev, self.common.stat().st_ino] == self.identity,
                "changed", "Git common-directory identity changed")
        require(self.refs().get(ref) == tip, "changed", "Exact local ref changed or became symbolic")
        attached = [t for t in self.trees() if t.get("branch") == ref]
        require(len(attached) <= 1, "changed", "Ref has ambiguous worktree registrations")
        tree = attached[0] if attached else None
        if tree:
            path = Path(tree["worktree"])
            no_symlinks(path)
            require(path.is_dir() and not any(k in tree for k in ("locked", "prunable", "detached", "bare"))
                    and tree.get("HEAD") == tip, "changed", "Locked, missing or abnormal worktree")
            dotgit = path / ".git"
            if path == self.primary:
                registration = str(self.common)
            else:
                regular(dotgit)
                require(dotgit.stat().st_size < 4096, "changed", "Abnormal worktree registration")
                content = dotgit.read_text().strip()
                require(content.startswith("gitdir: "), "changed", "Unknown worktree registration")
                registration = content[8:]
                admin = Path(registration)
                no_symlinks(admin)
                require(admin.parent == self.common / "worktrees" and admin.is_dir()
                        and (admin / "gitdir").read_text().strip() == str(dotgit),
                        "changed", "Worktree registration is not reciprocal")
            return {"ref": ref, "tip": tip, "path": str(path), "registration": registration,
                    "device": path.stat().st_dev, "inode": path.stat().st_ino}
        return {"ref": ref, "tip": tip, "path": None, "registration": None}


@contextmanager
def file_lock(path):
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        regular(path)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Deferred("busy", "Coordination lock is busy") from None
        yield
    finally:
        os.close(descriptor)


class Coordination:
    def __init__(self, repository, directory=None):
        base = directory or Path.home() / ".local/state/wnz-repo-cleanup"
        base = Path(base)
        no_symlinks(base)
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(base.stat().st_uid == os.getuid() and not base.stat().st_mode & 0o077,
                "owner", "Coordination directory must be private and user-owned")
        key = hashlib.sha256(os.fsencode(str(repository.common))).hexdigest()
        self.directory = base / key
        self.directory.mkdir(mode=0o700, exist_ok=True)
        no_symlinks(self.directory)
        require(self.directory.stat().st_uid == os.getuid() and not self.directory.stat().st_mode & 0o077,
                "owner", "Unsafe coordination directory")
        self.path = self.directory / "state.json"
        self.repository = repository

    def load(self):
        if not self.path.exists():
            return {"schema": 1, "common": self.repository.identity, "bindings": {}, "owners": {}, "cursor": 0}
        regular(self.path, private=True)
        data = read_json(self.path)
        require(isinstance(data, dict) and data.get("schema") == 1
                and data.get("common") == self.repository.identity
                and isinstance(data.get("bindings"), dict) and isinstance(data.get("owners"), dict)
                and type(data.get("cursor")) is int, "changed", "Coordination state is malformed or belongs to a replaced repository")
        return data

    def save(self, data):
        descriptor, name = tempfile.mkstemp(prefix=".state-", dir=self.directory)
        try:
            with os.fdopen(descriptor, "w") as stream:
                json.dump(data, stream, ensure_ascii=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    @contextmanager
    def locked(self):
        with file_lock(self.directory / "cleanup.lock"):
            self.data = self.load()
            yield self


def topic(ref):
    name = ref.removeprefix("refs/heads/")
    prefix, separator, suffix = name.partition("/")
    return (len(name) <= 240 and separator == "/" and bool(suffix) and prefix in TOPICS
            and name not in LONG_LIVED and prefix not in NAMESPACES)


def identity(repository, ref, state):
    remotes = repository.git("remote").stdout.splitlines()
    require(0 < len(remotes) <= 8, "provider", "Missing or ambiguous GitHub remotes")
    mapping = {}
    for remote in remotes:
        fetch = repository.git("remote", "get-url", "--all", "--", remote).stdout.splitlines()
        push = repository.git("remote", "get-url", "--push", "--all", "--", remote).stdout.splitlines()
        require(len(fetch) == 1 and len(push) == 1 and remote_repository(fetch[0]) == remote_repository(push[0]),
                "provider", "Conflicting remote destinations")
        mapping[remote] = remote_repository(fetch[0])
    name = ref[len("refs/heads/"):]
    upstream = repository.git("config", "--get", f"branch.{name}.remote", check=False)
    merge = repository.git("config", "--get", f"branch.{name}.merge", check=False)
    if upstream.returncode == 0:
        require(upstream.stdout.strip() in mapping and merge.returncode == 0 and merge.stdout.strip() == ref,
                "provider", "Branch upstream does not bind the exact head")
        head_name = mapping[upstream.stdout.strip()]
    else:
        require(upstream.returncode == 1 and merge.returncode == 1 and len(set(mapping.values())) == 1,
                "provider", "Head repository mapping is ambiguous")
        head_name = next(iter(mapping.values()))
    head = repository.commands.api(f"repos/{head_name}")
    require(isinstance(head, dict) and head.get("full_name", "").lower() == head_name
            and type(head.get("id")) is int and head["id"] > 0
            and type(head.get("fork")) is bool, "provider", "Head repository identity is incomplete")
    if head["fork"]:
        parent = head.get("parent")
        require(isinstance(parent, dict) and type(parent.get("id")) is int
                and isinstance(parent.get("full_name"), str), "provider", "Fork parent is unknown")
        base_name = parent["full_name"].lower()
        require(REPOSITORY.fullmatch(base_name) and set(mapping.values()) == {head_name, base_name},
                "provider", "Fork/base remotes do not uniquely bind both repositories")
        base = repository.commands.api(f"repos/{base_name}")
        require(base.get("id") == parent["id"] and base.get("full_name", "").lower() == base_name,
                "provider", "Fork parent identity changed")
    else:
        require(set(mapping.values()) == {head_name}, "provider", "Multiple unrelated repository destinations")
        base_name, base = head_name, head
    require(isinstance(base.get("default_branch"), str) and base["default_branch"], "provider", "Live default branch unknown")
    binding = {"head": [head_name, head["id"]], "base": [base_name, base["id"]], "remotes": mapping}
    old = state["bindings"].get(ref)
    require(old is None or old == binding, "provider", "Stored repository binding changed; inspect identity before recovery")
    state["bindings"][ref] = binding
    require(isinstance(head.get("default_branch"), str) and head["default_branch"],
            "provider", "Live head-repository default branch unknown")
    return binding, {base["default_branch"], head["default_branch"]}


def protection(repository, ref, binding, default):
    name = ref[len("refs/heads/"):]
    require(name not in default and name not in LONG_LIVED and name.partition("/")[0] not in NAMESPACES,
            "provider", "Protected default or long-lived branch", recovery_required=False)
    retained = repository.git("config", "--get-all", "wnz.cleanup.retainRef", check=False)
    require(retained.returncode in (0, 1), "provider", "Local/global retention evidence unavailable")
    require(ref not in retained.stdout.splitlines(), "provider", "Explicit local/global retention ref",
            recovery_required=False)
    base = binding["base"][0]
    # Applicable rules include rulesets; branch protection rules cover legacy policy,
    # including a deleted head for which GET /branches/{name} cannot supply evidence.
    for target in sorted({binding["head"][0], base}):
        used = repository.commands.api(f"repos/{target}/pulls?" + urlencode({"state": "all", "base": name, "per_page": 1}))
        require(isinstance(used, list) and not used, "provider", "Candidate is used as a PR base",
                recovery_required=not (isinstance(used, list) and any(
                    isinstance(row, dict) and type(row.get("number")) is int and row["number"] > 0 for row in used)))
        rules = repository.commands.api(f"repos/{target}/rules/branches/{quote(name, safe='')}")
        require(isinstance(rules, list) and not rules, "provider", "Applicable ruleset protection or unknown rules",
                recovery_required=not (isinstance(rules, list) and any(
                    isinstance(rule, dict) and isinstance(rule.get("type"), str) and rule["type"] for rule in rules)))
        owner, project = target.split("/")
        graph = repository.commands.api(
            'query { repository(owner: "' + owner + '", name: "' + project + '") { '
            'branchProtectionRules(first: 100) { nodes { pattern } pageInfo { hasNextPage } } } }', graphql=True)
        try:
            protection_rules = graph["data"]["repository"]["branchProtectionRules"]
            require(protection_rules["pageInfo"]["hasNextPage"] is False
                    and isinstance(protection_rules["nodes"], list), "provider", "Incomplete legacy protection inventory")
            for rule in protection_rules["nodes"]:
                require(isinstance(rule, dict) and isinstance(rule.get("pattern"), str),
                        "provider", "Malformed legacy protection rule")
                require(not legacy_match(rule["pattern"], name), "provider", "Legacy branch protection applies",
                        recovery_required=False)
        except (KeyError, TypeError):
            raise Deferred("provider", "Legacy branch protection evidence unavailable") from None


def legacy_match(pattern, name):
    """Conservative GitHub pathname-glob subset; unsupported syntax defers."""
    require(pattern and len(pattern) <= 256 and not any(c in pattern for c in "[\\{}"),
            "provider", "Legacy protection pattern needs authoritative classification")
    tokens, index = [], 0
    while index < len(pattern):
        if pattern[index:index + 3] == "**/":
            tokens.append("(?:.*/)?")
            index += 3
        elif pattern[index:index + 2] == "**":
            tokens.append(".*")
            index += 2
        else:
            char = pattern[index]
            tokens.append("[^/]*" if char == "*" else "[^/]" if char == "?" else re.escape(char))
            index += 1
    return re.fullmatch("".join(tokens), name) is not None


def merge_proof(repository, ref, tip, binding, hint=None):
    head, base = binding["head"], binding["base"]
    name = ref[len("refs/heads/"):]
    hinted = None
    if type(hint) is int and 0 < hint <= 2147483647:
        hinted = repository.commands.api(f"repos/{base[0]}/pulls/{hint}")
    query = urlencode({"state": "all", "head": head[0].split("/")[0] + ":" + name, "per_page": 100})
    rows = repository.commands.api(f"repos/{base[0]}/pulls?{query}")
    require(isinstance(rows, list) and len(rows) < 100 and all(isinstance(r, dict) for r in rows),
            "provider", "PR discovery incomplete or exceeds query budget")
    def matches(row):
        try:
            return (row["head"]["ref"] == name and row["head"]["sha"] == tip
                    and row["head"]["repo"]["id"] == head[1] and row["base"]["repo"]["id"] == base[1])
        except (KeyError, TypeError):
            return False
    for row in rows:
        require(type(row.get("number")) is int and row["number"] > 0, "provider", "Malformed PR number")
        for side in ("head", "base"):
            value = row.get(side)
            require(isinstance(value, dict) and isinstance(value.get("repo"), dict)
                    and type(value["repo"].get("id")) is int and isinstance(value.get("ref"), str),
                    "provider", "Malformed PR discovery")
        exact_oid(row["head"].get("sha"))
    exact = [r for r in rows if matches(r)]
    require(len(exact) == 1, "provider", "No unique exact historical PR head", recovery_required=bool(rows))
    number = exact[0].get("number")
    require(type(number) is int and number > 0, "provider", "Invalid PR number")
    # A parsed hint is never authority; complete discovery remains mandatory.
    pr = hinted if isinstance(hinted, dict) and hinted.get("number") == number else repository.commands.api(f"repos/{base[0]}/pulls/{number}")
    require(matches(pr) and pr.get("number") == number and pr.get("merged") is True
            and pr.get("state") == "closed" and pr.get("merged_at")
            and pr["base"].get("ref") in BASES, "provider", "PR is unmerged or its exact head/base changed",
            recovery_required=not (matches(pr) and pr.get("number") == number
                and pr["base"].get("ref") in BASES and pr.get("merged") is False
                and pr.get("state") in ("open", "closed") and "merged_at" in pr and pr["merged_at"] is None
                and isinstance(pr["head"]["repo"].get("full_name"), str)
                and isinstance(pr["base"]["repo"].get("full_name"), str)
                and pr["head"]["repo"].get("full_name", "").lower() == head[0]
                and pr["base"]["repo"].get("full_name", "").lower() == base[0]))
    require(pr["head"]["repo"].get("full_name", "").lower() == head[0]
            and pr["base"]["repo"].get("full_name", "").lower() == base[0],
            "provider", "PR repository identity disagrees")
    merge = exact_oid(pr.get("merge_commit_sha"))
    base_ref = "refs/heads/" + pr["base"]["ref"]
    def live_tip():
        response = repository.commands.api(f"repos/{base[0]}/git/ref/heads/{quote(pr['base']['ref'], safe='')}")
        require(response.get("ref") == base_ref and response.get("object", {}).get("type") == "commit",
                "provider", "Intended base ref is missing or malformed")
        return exact_oid(response["object"].get("sha"))
    base_tip = live_tip()
    comparison = repository.commands.api(f"repos/{base[0]}/compare/{merge}...{base_tip}")
    require(comparison.get("status") in {"ahead", "identical"}
            and comparison.get("merge_base_commit", {}).get("sha") == merge
            and comparison.get("base_commit", {}).get("sha") == merge,
            "provider", "Merged result is not retained by the live intended base")
    require(live_tip() == base_tip, "provider", "Live base moved while proving merge")
    return {"number": number, "base_ref": base_ref, "base_tip": base_tip,
            "merge_oid": merge, "head_repository": head, "base_repository": base}


def flow_shape(value, required, optional=()):
    require(isinstance(value, dict) and set(required) <= value.keys()
            and value.keys() <= set(required) | set(optional), "flow", "Malformed schema-1 flow object")


def flow_string(value):
    require(isinstance(value, str), "flow", "Malformed flow string")


def positive_integer(value):
    require(type(value) is int and value > 0, "flow", "Malformed positive flow integer")


def flow_time(value):
    flow_string(value)
    require(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", value),
            "flow", "Malformed flow timestamp")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def validate_flow(data):
    """Bundled schema-1 boundary, independent of repository-installed plugins."""
    flow_shape(data, {"schema", "ticket", "title", "status", "step", "updated_at", "branches", "prs",
                      "gsd_quick", "plan_revision", "steps", "approvals", "simplicity", "reviews", "tasks", "baseline", "next"},
               {"linear_id"})
    require(type(data["schema"]) is int and data["schema"] == 1 and data["status"] in {"active", "paused", "done"}
            and type(data["step"]) is int and 1 <= data["step"] <= 13, "flow", "Unsupported or malformed flow state")
    for key in ("ticket", "title", "next"):
        flow_string(data[key])
    require(bool(data["ticket"]), "flow", "Empty flow ticket")
    for key in ("linear_id", "gsd_quick", "baseline"):
        if data.get(key) is not None:
            flow_string(data[key])
    if data["plan_revision"] is not None:
        positive_integer(data["plan_revision"])
    require(isinstance(data["branches"], list) and all(isinstance(b, str) for b in data["branches"])
            and isinstance(data["prs"], list), "flow", "Malformed flow association")
    for number in data["prs"]:
        positive_integer(number)
    updated = flow_time(data["updated_at"])
    require(data["status"] != "done" or data["step"] == 13, "flow", "Done flow has a nonterminal step")
    require(isinstance(data["steps"], dict) and isinstance(data["tasks"], dict), "flow", "Malformed flow steps/tasks")
    for key, step in data["steps"].items():
        require(key in {str(n) for n in range(1, 14)}, "flow", "Unknown flow step")
        flow_shape(step, {"state", "evidence"}, {"started_at", "completed_at"})
        require(step["state"] in {"active", "done", "skipped", "n/a"}, "flow", "Malformed flow step state")
        flow_string(step["evidence"])
        if step["state"] == "active":
            require(key == str(data["step"]) and data["status"] != "done" and "completed_at" not in step,
                    "flow", "Inconsistent active flow step")
    for task in data["tasks"].values():
        if isinstance(task, str):
            require(task in {"pending", "in_progress", "done"}, "flow", "Malformed task state")
            continue
        flow_shape(task, {"status"}, {"summary", "started_at", "completed_at"})
        require(task["status"] in {"pending", "in_progress", "done"}, "flow", "Malformed task status")
        if "summary" in task:
            flow_string(task["summary"])
            require(0 < len(task["summary"].strip()) <= 200, "flow", "Malformed task summary")
        require(task["status"] != "pending" or not {"started_at", "completed_at"} & task.keys(), "flow", "Pending task has times")
        require(task["status"] != "in_progress" or "completed_at" not in task, "flow", "Open task is completed")
    for item in [*data["steps"].values(), *(t for t in data["tasks"].values() if isinstance(t, dict))]:
        times = {key: flow_time(item[key]) for key in ("started_at", "completed_at") if key in item}
        require(all(t <= updated for t in times.values()) and not
                (len(times) == 2 and times["completed_at"] < times["started_at"]), "flow", "Inconsistent flow times")
    flow_shape(data["approvals"], {"plan", "content"})
    for key, approval in data["approvals"].items():
        if approval is None:
            continue
        flow_shape(approval, {"at", "evidence", "revision" if key == "plan" else "summary"})
        flow_string(approval["at"])
        require(re.fullmatch(r"\d{4}-\d{2}-\d{2}", approval["at"]), "flow", "Malformed approval date")
        date.fromisoformat(approval["at"])
        flow_string(approval["evidence"])
        if key == "plan":
            positive_integer(approval["revision"])
        else:
            flow_string(approval["summary"])
    require(isinstance(data["simplicity"], list) and isinstance(data["reviews"], list), "flow", "Malformed flow reviews")
    for item in data["simplicity"]:
        flow_shape(item, {"plan_revision", "removed"})
        positive_integer(item["plan_revision"])
        require(isinstance(item["removed"], list) and all(isinstance(s, str) for s in item["removed"]), "flow", "Malformed simplicity record")
    for review in data["reviews"]:
        flow_shape(review, {"kind", "cycle", "round", "verdict", "reviewer_model", "findings"}, {"task", "plan_revision"})
        require(review["kind"] in {"plan", "task", "content", "final", "pr"}
                and review["verdict"] in {"APPROVED", "REVISE", "CLARIFICATION_REQUIRED", "CLEAN", "FINDINGS"}
                and isinstance(review["findings"], list), "flow", "Malformed review record")
        for key in ("cycle", "round", "plan_revision"):
            if key in review:
                positive_integer(review[key])
        for key in ("reviewer_model", "task"):
            if key in review:
                flow_string(review[key])
        for finding in review["findings"]:
            flow_shape(finding, {"severity", "summary", "disposition"})
            require(finding["severity"] in {"High", "Medium", "Low"}, "flow", "Malformed finding severity")
            flow_string(finding["summary"])
            flow_string(finding["disposition"])


def flow_inventory(repository, ref, proof, stack):
    root = repository.primary / ".planning/drafts"
    no_symlinks(root)
    if not root.exists():
        return None
    require(root.is_dir(), "flow", "Authoritative flow root is unreadable")
    entries = sorted(root.iterdir())
    require(len(entries) <= 256, "flow", "Flow inventory exceeds budget")
    snapshot = []
    for directory in entries:
        require(not directory.is_symlink(), "flow", "Ambiguous authoritative flow directory")
        if not directory.is_dir():
            continue
        path = directory / "FLOW.json"
        if not path.exists():
            require(not path.is_symlink(), "flow", "Broken authoritative flow record")
            continue
        data, before = read_json(path, with_bytes=True)
        validate_flow(data)
        branch_match = ref in data["branches"] or ref[len("refs/heads/"):] in data["branches"]
        number_match = proof["number"] in data["prs"]
        require(not number_match or branch_match, "flow", "Ambiguous schema-1 PR-number association")
        if branch_match:
            require(not data["prs"] or number_match, "flow", "Branch and PR flow association disagree")
            stack.enter_context(file_lock(path.with_name("FLOW.json.lock")))
            require(path.read_bytes() == before and read_json(path) == data, "flow", "Flow changed while acquiring its lock")
            steps = data["steps"]
            require(data.get("status") == "done" and data.get("step") == 13
                    and all(isinstance(s, dict) and s.get("state") != "active" for s in steps.values())
                    and all(steps.get(n, {}).get("state") == "done" for n in ("11", "13"))
                    and steps.get("12", {}).get("state") in {"done", "skipped", "n/a"},
                    "flow", "Matching feature flow is not finalized")
        snapshot.append((str(path), before))
    return (tuple(str(p) for p in entries), snapshot)


def flow_unchanged(repository, snapshot):
    root = repository.primary / ".planning/drafts"
    no_symlinks(root)
    if snapshot is None:
        require(not root.exists(), "flow", "Flow inventory appeared concurrently; retry")
    else:
        names, records = snapshot
        require(tuple(str(p) for p in sorted(root.iterdir())) == names
                and [(str(p), p.read_bytes()) for p in sorted(root.glob("*/FLOW.json"))] == records,
                "flow", "Authoritative flow inventory changed; retry")


def process_identity(commands, pid):
    require(type(pid) is int and pid > 1, "owner", "Invalid owner process anchor")
    value = commands.run(["ps", "-p", str(pid), "-o", "lstart=", "-o", "ppid="], check=False)
    fields = value.stdout.strip().rsplit(None, 1)
    require(value.returncode == 0 and len(fields) == 2 and fields[1].isdigit(),
            "owner", "Owner process identity is stale or unavailable")
    return {"pid": pid, "started": fields[0]}, int(fields[1])


def caller_owner(commands, pid):
    anchor, _ = process_identity(commands, pid)
    current = os.getpid()
    for _ in range(64):
        if current == pid:
            return anchor
        _, current = process_identity(commands, current)
        if current <= 1:
            break
    raise Deferred("owner", "Owner anchor is not in this caller's process ancestry")


def owned_process(commands, pid, owner_pid):
    for _ in range(64):
        if pid == owner_pid:
            return True
        _, pid = process_identity(commands, pid)
        if pid <= 1:
            return False
    raise Deferred("owner", "Process ancestry exceeds ownership budget")


def cwd_users(commands, path):
    # lsof is a veto only. Empty output from a failed/incomplete inventory is unknown.
    output = commands.run(["lsof", "-nP", "-a", "-d", "cwd", "-Fpn"], check=False)
    require(output.returncode == 0 and not output.stderr.strip() and output.stdout.startswith("p"),
            "owner", "Live cwd inventory unavailable or incomplete")
    users, pid = [], None
    for line in output.stdout.splitlines():
        if line.startswith("p"):
            require(line[1:].isdigit(), "owner", "Malformed process inventory")
            pid = int(line[1:])
        elif line.startswith("n"):
            require(pid is not None and line[1:].startswith("/"), "owner", "Incomplete live cwd inventory")
            cwd = Path(line[1:])
            require(cwd.exists(), "owner", "Missing/deleted cwd requires owner recovery")
            if cwd.resolve().is_relative_to(path):
                users.append(pid)
    return users


def owner_guard(repository, coordination, ref, snapshot):
    require(coordination.load() == coordination.data, "owner", "Coordination evidence changed outside its lock")
    record = coordination.data["owners"].get(ref)
    require(isinstance(record, dict) and record.get("snapshot") == snapshot
            and record.get("coverage") == "exclusive-protocol-v1", "owner", "Ownership unknown or release does not match exact candidate")
    require(record.get("released") is True, "owner", "Recorded owner has not positively released this candidate")
    owner = record.get("owner")
    require(isinstance(owner, dict), "owner", "Owner evidence malformed")
    pid = owner.get("pid")
    require(type(pid) is int and pid > 1 and isinstance(owner.get("started"), str),
            "owner", "Release owner identity is malformed")
    process = repository.commands.run(["ps", "-p", str(pid), "-o", "lstart=", "-o", "ppid="], check=False)
    if process.returncode == 0:
        actual, _ = process_identity(repository.commands, pid)
        require(actual == owner, "owner", "Owner PID was reused; require authoritative recovery")
    else:
        require(process.returncode == 1 and not process.stdout.strip(), "owner", "Owner status unavailable")
        # A validated positive release survives session exit. Process absence
        # never creates that release, and a reused PID cannot impersonate it.
    # After a successful worktree removal the release still covers its own exact
    # missing registration, but only when both directory and registration are gone.
    if snapshot.get("path"):
        require(not cwd_users(repository.commands, Path(snapshot["path"])), "owner", "A live working directory still pins this worktree")
    return record


def data_guard(repository, snapshot, proof):
    path = Path(snapshot["path"]) if snapshot["path"] else None
    target = path or repository.repo
    gitdir = Path(repository.git("rev-parse", "--absolute-git-dir", repo=target).stdout.strip())
    for directory in {gitdir, repository.common}:
        for name in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "REBASE_HEAD", "BISECT_LOG",
                     "rebase-merge", "rebase-apply", "sequencer", "index.lock", "shallow", "info/grafts"):
            require(not (directory / name).exists(), "data", "Git operation or incomplete history is protected")
    require(not repository.git("for-each-ref", "--format=%(refname)", "refs/replace").stdout,
            "data", "Replacement objects prevent retained-history proof")
    if path:
        require(not repository.git("status", "--porcelain=v1", "-z", "--untracked-files=all",
                                   "--ignored=matching", repo=path).stdout,
                "data", "Staged, unstaged, untracked or ignored data is protected")
        require(not repository.git("config", "--bool", "--get", "core.sparseCheckout", repo=path, check=False).stdout.strip() == "true",
                "data", "Sparse checkout is protected")
        indexed = repository.git("ls-files", "--stage", "-v", "-z", repo=path).stdout.split("\0")
        require(all(not row or (row.startswith("H ") and not row.startswith("H 160000 ")) for row in indexed),
                "data", "Hidden, unmerged or submodule index state is protected")
        tracked = set(repository.git("ls-files", "-z", repo=path).stdout.split("\0")) - {""}
        parents = {parent.as_posix() for name in tracked for parent in Path(name).parents}
        seen = set()
        count = 0
        for directory, dirs, files in os.walk(path, followlinks=False):
            for name in list(dirs) + files:
                count += 1
                entry = Path(directory) / name
                relative = entry.relative_to(path).as_posix()
                if relative == ".git":
                    require(entry.is_file() and not entry.is_symlink(), "data", "Unexpected Git metadata")
                    continue
                require(count <= 50000, "data", "Local file inventory exceeds budget")
                if entry.is_symlink() or entry.is_file():
                    require(relative in tracked, "data", "Unknown local file is protected")
                    seen.add(relative)
                else:
                    require(entry.is_dir() and relative in parents,
                            "data", "Unknown directory or special file is protected")
        require(seen == tracked, "data", "Incomplete tracked-file inventory")
    # Exact historical PR head covers its own history after squash/rebase. Other
    # reflog tips need an independently retained ref or the verified base.
    refs = repository.refs()
    retained = [oid for ref, oid in refs.items() if ref != snapshot["ref"] and not topic(ref)]
    for row in repository.git("for-each-ref", "--format=%(refname)%09%(objectname)",
                              "refs/tags", "refs/remotes").stdout.splitlines():
        retained_ref, retained_oid = row.split("\t")
        if OID.fullmatch(retained_oid):
            retained.append(retained_oid)
    logs = [snapshot["ref"]] + (["HEAD"] if path else [])
    tips = set()
    for log in logs:
        result = repository.git("reflog", "show", "--format=%H", log, repo=target)
        tips.update(result.stdout.splitlines())
    require(len(tips) <= 256, "data", "Reflog history exceeds budget")
    for tip in tips:
        exact_oid(tip)
        if tip == snapshot["tip"]:
            continue
        for retained_tip in [snapshot["tip"], proof["base_tip"], *retained]:
            result = repository.git("merge-base", "--is-ancestor", tip, retained_tip, check=False)
            if result.returncode == 0:
                break
            require(result.returncode == 1, "data", "Retained-history reachability unavailable")
        else:
            raise Deferred("data", "Unique local reflog commits are protected")


def outcome(ref=None, tip=None, path=None, status="deferred", guard=None, reason=None, proof=None,
            recovery_required=True):
    return {"ref": ref, "tip": tip, "path": path, "status": status, "guard": guard,
            "reason": reason, "recovery_required": recovery_required,
            "next_action": NEXT.get(guard, "Inspect eligibility and retry from a retained checkout.")
                if recovery_required else "Retain this ref; no cleanup recovery is needed.",
            "merge_verified": proof is not None, "pr": proof}


def candidate(repository, coordination, ref, tip, mutate, hint=None):
    snapshot, proof = None, None
    try:
        snapshot = repository.snapshot(ref, tip)
        binding, default = identity(repository, ref, coordination.data)
        protection(repository, ref, binding, default)
        proof = merge_proof(repository, ref, tip, binding, hint)
        coordination.save(coordination.data)
        with ExitStack() as stack:
            inventory = flow_inventory(repository, ref, proof, stack)
            if snapshot["path"]:
                path = Path(snapshot["path"])
                require(path != repository.primary and path != repository.repo
                        and not Path.cwd().resolve().is_relative_to(path), "current", "Primary or invoking checkout is protected")
            # Recover a leftover ref only after confirmed disappearance of the
            # exact positively released tree. Missing/registered trees never pass.
            record = coordination.data["owners"].get(ref)
            owner_snapshot = snapshot
            if snapshot["path"] is None and isinstance(record, dict):
                old = record.get("snapshot", {})
                if old.get("path") and old.get("ref") == ref and old.get("tip") == tip:
                    require(not Path(old["path"]).exists() and not Path(old["registration"]).exists(),
                            "changed", "Partial removal still has a directory or registration")
                    owner_snapshot = old
            owner_guard(repository, coordination, ref, owner_snapshot)
            data_guard(repository, snapshot, proof)
            if not mutate:
                return outcome(ref, tip, snapshot["path"], "eligible", proof=proof)
            # Repeat every mutable guard before the first destructive boundary.
            require(repository.snapshot(ref, tip) == snapshot, "changed", "Candidate registration changed")
            fresh_binding, fresh_default = identity(repository, ref, coordination.data)
            require(fresh_binding == binding, "provider", "Repository identity changed")
            protection(repository, ref, binding, fresh_default)
            require(merge_proof(repository, ref, tip, binding, hint) == proof,
                    "provider", "Exact PR/base proof changed")
            flow_unchanged(repository, inventory)
            owner_guard(repository, coordination, ref, owner_snapshot)
            data_guard(repository, snapshot, proof)
            if snapshot["path"]:
                repository.git("worktree", "remove", "--", snapshot["path"])
                require(not Path(snapshot["path"]).exists() and not Path(snapshot["registration"]).exists(),
                        "changed", "Worktree removal outcome unknown; keep branch")
            require(repository.snapshot(ref, tip)["path"] is None, "changed", "Ref is still checked out")
            # Fresh identity, protections, flow and ownership cover the second
            # boundary independently, including partial-removal re-entry.
            fresh_binding, fresh_default = identity(repository, ref, coordination.data)
            require(fresh_binding == binding, "provider", "Identity changed after worktree removal")
            protection(repository, ref, binding, fresh_default)
            require(merge_proof(repository, ref, tip, binding, hint) == proof,
                    "provider", "Merge evidence changed after worktree removal")
            flow_unchanged(repository, inventory)
            owner_guard(repository, coordination, ref, owner_snapshot)
            data_guard(repository, {"ref": ref, "tip": tip, "path": None}, proof)
            require(repository.snapshot(ref, tip)["path"] is None, "changed", "Ref became checked out before CAS")
            # no-deref prevents a symbolic-ref race from following another ref;
            # expected-old-OID preserves concurrent ref movement.
            repository.git("update-ref", "--no-deref", "--stdin", input_text=f"start\ndelete {ref} {tip}\nprepare\ncommit\n")
            require(ref not in repository.refs(), "changed", "Ref removal outcome unknown")
            coordination.data["owners"].pop(ref, None)
            coordination.save(coordination.data)
            return outcome(ref, tip, snapshot["path"], "removed", proof=proof)
    except (Deferred, OSError, ValueError, KeyError, TypeError) as error:
        guard = error.guard if isinstance(error, Deferred) else "changed"
        reason = error.reason if isinstance(error, Deferred) else "Incomplete or malformed local/provider state"
        return outcome(ref, tip, snapshot.get("path") if snapshot else None,
                       guard=guard, reason=reason, proof=proof,
                       recovery_required=error.recovery_required if isinstance(error, Deferred) else True)


def run_cleanup(repo, mutate=False, pr_hint=None, *, commands=None, state_directory=None):
    """Version-1 adapter seam. No event parsing or client configuration effects."""
    results = []
    try:
        repository = Repository(repo, commands or Commands())
        refs = {ref: tip for ref, tip in repository.refs().items() if topic(ref)}
        if not refs:
            return {"version": 1, "status": "quiet", "candidates": []}
        coordination = Coordination(repository, state_directory)
        with coordination.locked():
            ordered = sorted(refs)
            cursor = coordination.data["cursor"] % len(ordered)
            selected = (ordered[cursor:] + ordered[:cursor])[:2]
            # Rotate the first slot even when its candidate exhausts the shared
            # budget, so every retained candidate can start a later operation.
            coordination.data["cursor"] = (cursor + 1) % len(ordered)
            coordination.save(coordination.data)
            for ref in selected:
                results.append(candidate(repository, coordination, ref, refs[ref], mutate, pr_hint))
        return {"version": 1, "status": "ok", "candidates": results}
    except (Deferred, OSError, ValueError, KeyError, TypeError) as error:
        guard = error.guard if isinstance(error, Deferred) else "changed"
        reason = error.reason if isinstance(error, Deferred) else "Incomplete or malformed local/provider state"
        return {"version": 1, "status": "deferred", "candidates": results,
                "guard": guard, "reason": reason, "next_action": NEXT[guard],
                "recovery_required": error.recovery_required if isinstance(error, Deferred) else True}


def transition(repo, ref, action, owner_pid, *, commands=None, state_directory=None):
    repository = Repository(repo, commands or Commands())
    require(topic(ref), "owner", "Only exact eligible refs use this coordination protocol")
    coordination = Coordination(repository, state_directory)
    with coordination.locked():
        tip = repository.refs().get(ref)
        require(tip is not None, "owner", "Exact ref does not exist")
        snapshot = repository.snapshot(ref, tip)
        owner = caller_owner(repository.commands, owner_pid)
        previous = coordination.data["owners"].get(ref)
        if previous:
            require(previous.get("owner") == owner, "owner", "Another or stale owner holds this ref; authoritative recovery required")
        if action == "claim":
            if snapshot["path"]:
                require(repository.repo == Path(snapshot["path"]), "owner", "Claim a linked worktree from inside that exact checkout")
                users = cwd_users(repository.commands, Path(snapshot["path"]))
                require(all(owned_process(repository.commands, pid, owner_pid) for pid in users),
                        "owner", "Unknown participant has a live working directory in this worktree")
            coordination.data["owners"][ref] = {"snapshot": snapshot, "owner": owner,
                                               "coverage": "exclusive-protocol-v1", "released": False}
        else:
            require(previous and previous.get("snapshot") == snapshot, "owner", "Claim changed; reclaim before releasing")
            if snapshot["path"]:
                path = Path(snapshot["path"])
                require(repository.repo != path and not Path.cwd().resolve().is_relative_to(path),
                        "current", "Release from outside the target checkout")
            # Release records owner intent. A still-pinned client cwd remains a
            # veto during cleanup and may clear at a later startup.
            previous["released"] = True
        coordination.save(coordination.data)
    return {"version": 1, "status": action + "ed", "ref": ref, "snapshot": snapshot, "owner": owner}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("inspect", "run", "claim", "release"))
    parser.add_argument("repo")
    parser.add_argument("--ref")
    parser.add_argument("--owner-pid", type=int)
    args = parser.parse_args()
    if args.command in {"claim", "release"}:
        require(args.ref and args.owner_pid, "owner", "Owner commands require --ref refs/heads/... and --owner-pid ANCESTOR_PID")
        result = transition(args.repo, args.ref, args.command, args.owner_pid)
    else:
        result = run_cleanup(args.repo, mutate=args.command == "run")
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    try:
        main()
    except (Deferred, OSError, ValueError, KeyError, TypeError) as error:
        guard = error.guard if isinstance(error, Deferred) else "changed"
        print(json.dumps({"version": 1, "status": "deferred", "guard": guard,
                          "reason": error.reason if isinstance(error, Deferred) else "Incomplete local state",
                          "next_action": NEXT[guard]}))
