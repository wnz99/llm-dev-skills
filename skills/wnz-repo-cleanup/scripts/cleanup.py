"""Bounded Git housekeeping. Discovery never authorizes removal."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


def git(repo, *args, check=True, input_text=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("GIT_")}
    result = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(repo), *args],
        env=env, capture_output=True, text=True, input=input_text)
    if check and result.returncode:
        raise ValueError(result.stderr.strip() or "Git command failed")
    return result


def root(path):
    return Path(git(path, "rev-parse", "--show-toplevel").stdout.strip()).resolve()


def oid(repo, ref):
    return git(repo, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").stdout.strip()


def merged(repo, tip, base):
    result = git(repo, "merge-base", "--is-ancestor", tip, base, check=False)
    if result.returncode not in (0, 1):
        raise ValueError(result.stderr.strip() or "Cannot establish ancestry")
    return result.returncode == 0


def worktrees(repo):
    records = []
    for block in git(repo, "worktree", "list", "--porcelain", "-z").stdout.split("\0\0"):
        record = {}
        for field in block.split("\0"):
            if field:
                key, _, value = field.partition(" ")
                record[key] = value
        if record:
            records.append(record)
    return records


def status(repo):
    return git(repo, "status", "--porcelain=v1", "--untracked-files=normal",
               "--ignored=matching").stdout


def protected_branch(name, base_ref):
    return (name in {"main", "master", "develop", "dev", "trunk", "stable"}
            or name.startswith("release/") or f"refs/heads/{name}" == base_ref)


def integration(repo, tip, base):
    ancestor = merged(repo, tip, base)
    commits = git(repo, "log", "-20", "--format=%H %s", f"{base}..{tip}").stdout.splitlines()
    patches = [] if ancestor else git(repo, "cherry", base, tip).stdout.splitlines()
    difference = git(repo, "diff", "--no-ext-diff", "--no-textconv", "--quiet", base, tip, check=False)
    if difference.returncode not in (0, 1):
        raise ValueError("Cannot compare branch trees")
    return {"ancestor_of_base": ancestor, "commits_outside_base": commits,
            "commits_outside_base_count": int(git(repo, "rev-list", "--count", f"{base}..{tip}").stdout),
            "patch_equivalent_commits": [row[2:] for row in patches if row.startswith("- ")],
            "unique_patch_commits": [row[2:] for row in patches if row.startswith("+ ")],
            "same_tree_as_base": difference.returncode == 0}


def status_entries(repo):
    fields = git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all",
                 "--ignored=matching").stdout.split("\0")
    entries = []
    index = 0
    while index < len(fields):
        field = fields[index]
        index += 1
        if not field:
            continue
        entry = {"status": field[:2], "path": field[3:]}
        if "R" in field[:2] or "C" in field[:2]:
            entry["original_path"] = fields[index]
            index += 1
        entries.append(entry)
    return entries


REPRODUCIBLE_NAMES = {".fallow", ".next", ".nuxt", ".expo", ".turbo", ".parcel-cache",
                      ".pytest_cache", ".mypy_cache", ".ruff_cache", "test-results",
                      "playwright-report"}
COPY_LIMIT_FILES, COPY_LIMIT_BYTES = 1000, 100 * 1024 * 1024
IDENTICAL_COPY = "identical copy retained in primary worktree"
OUTPUT_FLAGS = (r"(?<![\w-])(?:--out-?dir|--outDir|--out|--output|--output-path|--dist-dir|-o|-d)"
                r"(?:=|\s+)[\"']?(?:\./)?")


def normalize_declared(values):
    """Declared paths are compared with status paths, which never end in '/'."""
    result = []
    for value in values:
        clean = os.path.normpath(value.strip()).replace(os.sep, "/")
        result.append("" if clean == "." else clean)
    return tuple(dict.fromkeys(result))


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def walk_files(path, limit=None):
    """Return regular files under path; None: link, special file, nested Git or over limit."""
    if path.is_symlink():
        return None
    if path.is_file():
        return [path]
    files = []
    for directory, dirs, names in os.walk(path, followlinks=False):
        for name in dirs + names:
            item = Path(directory) / name
            if item.is_symlink() or not (item.is_dir() or item.is_file()):
                return None
            if name == ".git":
                return None
            if item.is_file():
                files.append(item)
                if limit is not None and len(files) > limit:
                    return None
    return files


def counterpart_file(anchor, repo, item):
    """Return the primary worktree's regular file at the same path, without following links."""
    other = anchor / item.relative_to(repo)
    for parent in (other, *other.parents):
        if parent == anchor:
            return other if other.is_file() else None
        if parent.is_symlink():
            return None
    return None


def identical_copy(repo, relative, anchor):
    """Hash-only comparison; contents are never emitted."""
    if anchor == repo:
        return False
    files = walk_files(repo / relative, COPY_LIMIT_FILES)
    if not files:
        return False
    if sum(item.stat().st_size for item in files) > COPY_LIMIT_BYTES:
        return False
    for item in files:
        other = counterpart_file(anchor, repo, item)
        if (other is None or other.stat().st_size != item.stat().st_size
                or sha256(other) != sha256(item)):
            return False
    return True


def serena_reason(repo, relative, anchor):
    """Only untracked Serena parts are classified; tracked files never appear here."""
    files = walk_files(repo / relative)
    if files is None:
        return None
    for item in files:
        inner = item.relative_to(repo / ".serena").as_posix()
        if inner.startswith("cache/"):
            continue
        other = counterpart_file(anchor, repo, item) if anchor != repo else None
        if other is None:
            return None
        content, original = item.read_bytes(), other.read_bytes()
        if inner in {"project.yml", "project.local.yml"}:
            # Serena writes the checkout's name into its project configuration.
            content = re.sub(rb"(?m)^project_name:.*$", b"project_name: <checkout>", content)
            original = re.sub(rb"(?m)^project_name:.*$", b"project_name: <checkout>", original)
        if content != original:
            return None
    return "Serena data: cache regenerable; memories/config empty or identical to primary worktree"


def manifest(directory):
    try:
        data = json.loads((directory / "package.json").read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def depends_on(data, package):
    return any(isinstance(data.get(key), dict) and package in data[key]
               for key in ("dependencies", "devDependencies"))


def expo_app(directory):
    data = manifest(directory)
    configs = ["app.json"] + [f"app.config.{ext}" for ext in ("js", "ts", "json", "mjs", "cjs")]
    if data and depends_on(data, "expo") and any((directory / n).is_file() for n in configs):
        return "Expo app (app config + expo dependency)"
    return None


def build_producer(repo, path):
    """dist/build is generated only when its own package config writes there."""
    package = path.parent
    data = manifest(package)
    pattern = re.compile(OUTPUT_FLAGS + re.escape(path.name) + r"(?:/|[\"'\s;&|)]|$)")
    scripts = data.get("scripts") if data else None
    for name, command in (scripts.items() if isinstance(scripts, dict) else ()):
        if isinstance(command, str) and pattern.search(command):
            return f"package.json script '{name}' writes {path.name}"
    for config in sorted(package.glob("tsconfig*.json")):
        try:
            text = config.read_text()
        except OSError:
            continue
        for value in re.findall(r'"outDir"\s*:\s*"([^"]+)"', text):
            if Path(os.path.normpath(package / value)) == path:
                return f"{config.name} outDir"
    return None


def producer_reason(repo, relative):
    """Generated outputs whose producer is provable from repository configuration."""
    path = repo / relative
    name, parent = path.name, path.parent
    evidence = None
    if path.is_dir():
        if relative == ".nx" and (repo / "nx.json").is_file():
            evidence = "Nx cache; producer evidence: nx.json"
        elif name in {"dist", "build"}:
            found = build_producer(repo, path)
            evidence = found and f"build output; producer evidence: {found}"
        elif name == ".temp" and parent.name == "supabase" and (parent / "config.toml").is_file():
            evidence = "Supabase CLI state; producer evidence: supabase/config.toml"
        elif name in {"android", "ios"} and expo_app(parent):
            evidence = (f"Expo CNG native project (ignored, untracked); "
                        f"producer evidence: {expo_app(parent)}")
    elif path.is_file():
        if name == "expo-env.d.ts" and expo_app(parent):
            evidence = f"Expo type stub; producer evidence: {expo_app(parent)}"
        elif name == "storybook.requires.ts":
            for directory in path.parents:
                if not directory.is_relative_to(repo):
                    break
                data = manifest(directory)
                if data is not None:
                    if depends_on(data, "@storybook/react-native"):
                        evidence = ("Storybook React Native generated index; producer "
                                    "evidence: @storybook/react-native dependency")
                    break
    return evidence


def only_empty_dirs(path):
    files = walk_files(path, 100)
    return (path.is_dir() and files is not None
            and all(item.name == ".DS_Store" for item in files))


def generated_reason(repo, relative, anchor, declared=(), status="!!"):
    """Recognize reproducible outputs, never arbitrary directories by age/name."""
    relative = relative.rstrip("/")
    path = repo / relative
    if status not in {"!!", "??"}:
        return None
    if path.name == "node_modules" and (status == "!!" or path.is_symlink()):
        if (path.parent / "package.json").is_file():
            return "installed dependencies; unlink symlinks without following targets"
    if Path(relative).parts[0] == ".serena":
        return serena_reason(repo, relative, anchor)
    if path.name == ".DS_Store" and path.is_file() and not path.is_symlink():
        return "macOS Finder metadata"
    if status != "!!" or ".serena" in Path(relative).parts:
        return None
    if relative in declared:
        return "generated output explicitly identified by the caller"
    if path.is_symlink():
        return None
    if only_empty_dirs(path):
        return "empty ignored directory"
    reason = producer_reason(repo, relative)
    if reason:
        return reason
    if path.is_dir() and path.name in REPRODUCIBLE_NAMES:
        return "reproducible build, test or analysis output"
    if path.is_dir() and path.name == ".venv" and (path / "pyvenv.cfg").is_file():
        return "installed Python virtual environment"
    if path.is_dir() and path.name == "__pycache__":
        if all(p.is_file() and not p.is_symlink() and p.suffix == ".pyc"
               for p in path.iterdir()):
            return "Python bytecode cache"
    if identical_copy(repo, relative, anchor):
        return IDENTICAL_COPY
    return None


def generated_entries(repo, relative, reason=None):
    """Check metadata only; never follow links or hash dependency contents."""
    path = Path(os.path.abspath(repo / relative))
    if not path.is_relative_to(repo) or path == repo:
        raise ValueError("Generated output must be inside the worktree")
    for parent in path.parents:
        if parent == repo:
            break
        if parent.is_symlink():
            raise ValueError("Generated output has a symlink ancestor")
    literal = f":(literal){path.relative_to(repo).as_posix()}"
    if git(repo, "ls-files", "-z", "--", literal).stdout:
        raise ValueError("Generated output contains tracked files")
    parts = path.relative_to(repo).parts
    serena = parts[0] == ".serena" and bool(reason) and reason.startswith("Serena data")
    # Untracked (not ignored) entries are accepted only for content-verified kinds.
    untracked_ok = serena or path.name == ".DS_Store" or (
        path.name == "node_modules" and path.is_symlink()
        and (path.parent / "package.json").is_file())
    if (not untracked_ok
            and git(repo, "check-ignore", "--quiet", "--", str(path), check=False).returncode != 0):
        raise ValueError("Generated output must be ignored by Git")
    # A byte-identical copy retained in the primary worktree may sit under agent tool
    # config paths; credential stores and .env files stay protected regardless.
    agent_config = set() if reason == IDENTICAL_COPY else {".claude", ".codex", ".agents"}
    pending = [path]
    while pending:
        entry = pending.pop()
        parts = entry.relative_to(repo).parts
        if any(p in {".git", ".ssh", ".aws"} | agent_config
               or p == ".env" or p.startswith(".env.")
               or (p == ".serena" and not serena) for p in parts):
            raise ValueError("Generated output contains protected metadata or credentials")
        mode = entry.lstat().st_mode
        if stat.S_ISLNK(mode):
            continue
        if stat.S_ISDIR(mode):
            pending.extend(entry.iterdir())
        elif not stat.S_ISREG(mode):
            raise ValueError("Generated output contains special files")
    return literal


def file_evidence(repo, base, entry):
    result = dict(entry)
    path = repo / entry["path"]
    result["mtime_ns"] = path.lstat().st_mtime_ns if path.exists() or path.is_symlink() else None
    # Do not emit source, secrets or fuzzy semantic equivalence claims.
    relative = entry["path"].rstrip("/")
    files = walk_files(path, COPY_LIMIT_FILES) if path.exists() else None
    if files:
        # Evidence only: identical base content never makes uncommitted state disposable.
        names = [item.relative_to(repo).as_posix() for item in files]
        blobs = git(repo, "hash-object", "--no-filters", "--stdin-paths",
                    input_text="\n".join(str(item) for item in files) + "\n").stdout.split()
        rows = git(repo, "cat-file", "--batch-check=%(objectname) %(objecttype)",
                   input_text="".join(f"{base}:{name}\n" for name in names)).stdout.splitlines()
        in_base = {name: row.split()[0] for name, row in zip(names, rows)
                   if row.endswith(" blob")}
        result["exists_in_base"] = len(in_base) == len(names)
        result["matches_base_content"] = all(in_base.get(name) == blob
                                             for name, blob in zip(names, blobs))
        if path.is_file() and not path.is_symlink():
            result["seen_in_base_history"] = bool(git(
                repo, "log", "-1", "--format=%H", f"--find-object={blobs[0]}", base, "--",
                relative).stdout.strip())
    result["disposition"] = "KEEP: uncommitted state, even if content exists in base history"
    return result


def worktree_evidence(repo, tree, base, anchor, declared=()):
    path = Path(tree["worktree"])
    evidence = integration(repo, tree["HEAD"], base)
    blockers = []
    if path.resolve() in {repo, anchor} or "locked" in tree or "prunable" in tree or not path.exists():
        blockers.append("current, primary, locked or missing worktree")
    if not evidence["ancestor_of_base"]:
        blockers.append("tip is not an ancestor of base; patch equivalence does not authorize deletion")
    outputs, dirty, missing = [], [], []
    if path.exists() and "prunable" not in tree:
        # One declared list serves every worktree; outputs absent here are skipped.
        missing = [item for item in declared
                   if not (path / item).exists() and not (path / item).is_symlink()]
        for entry in status_entries(path):
            reason = generated_reason(path, entry["path"], anchor, declared, entry["status"])
            if reason:
                try:
                    generated_entries(path, entry["path"], reason)
                except ValueError as error:
                    dirty.append({**entry, "disposition": f"KEEP: {error}"})
                    continue
                outputs.append({"path": entry["path"], "reason": reason})
            else:
                dirty.append(file_evidence(path, base, entry))
        if dirty:
            blockers.append("uncommitted or unknown local data")
    return {**evidence, "blockers": blockers, "dirty_files": dirty,
            "generated_outputs": outputs, "declared_outputs_absent": missing,
            "decision": "KEEP" if blockers else "DELETE_CANDIDATE",
            "ownership": "verify session roster before proposing deletion"}


def sibling_inventory(anchor, trees):
    registered = {Path(tree["worktree"]).resolve() for tree in trees}
    result = []
    for path in sorted(anchor.parent.iterdir()):
        if not path.name.startswith(anchor.name + "-") or not (path.is_dir() or path.is_symlink()):
            continue
        if path.is_symlink():
            kind = "symlink; keep"
        elif path.resolve() in registered:
            kind = "registered_worktree"
        else:
            top = git(path, "rev-parse", "--show-toplevel", check=False)
            kind = "separate_repository" if top.returncode == 0 and Path(top.stdout.strip()).resolve() == path.resolve() else "unregistered_or_unknown"
        result.append({"path": str(path), "kind": kind,
                       "decision": "SEE_WORKTREE" if kind == "registered_worktree" else "KEEP",
                       "reason": "name alone is not disposal evidence"})
    return result


def pull_requests(repo, enabled):
    """Optional GitHub evidence; the core inventory never depends on network access."""
    if not enabled:
        return None, "skipped (--offline)"
    try:
        result = subprocess.run(
            ["gh", "pr", "list", "--state", "all", "--limit", "300", "--json",
             "number,state,headRefName,headRefOid,mergedAt"],
            cwd=repo, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, f"unknown: gh unavailable ({type(error).__name__})"
    if result.returncode:
        return None, "unknown: gh failed or is unauthenticated"
    try:
        rows = json.loads(result.stdout)
    except ValueError:
        return None, "unknown: unreadable gh output"
    by_branch = {}
    for row in rows:
        by_branch.setdefault(row.get("headRefName"), []).append(row)
    return by_branch, "gh pr list"


def remote_evidence(repo, base, name, upstream, base_tip, base_ref, prs):
    remote_ref = upstream or (f"origin/{name}" if git(
        repo, "show-ref", "--verify", "--quiet", f"refs/remotes/origin/{name}",
        check=False).returncode == 0 else None)
    result = {"upstream": upstream or None, "remote_ref": remote_ref, "remote_tip": None,
              "remote_tip_in_base": None}
    if remote_ref:
        found = git(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/{remote_ref}^{{commit}}",
                    check=False)
        if found.returncode == 0:
            result["remote_tip"] = found.stdout.strip()
            result["remote_tip_in_base"] = merged(repo, result["remote_tip"], base_tip)
    if prs is None:
        result["pull_request"] = "unknown"
    else:
        rows = sorted(prs.get(name, []), key=lambda row: row.get("number", 0), reverse=True)
        result["pull_request"] = ({key: rows[0].get(key) for key in
                                   ("number", "state", "mergedAt", "headRefOid")}
                                  if rows else "none found")
    remote, _, branch = (remote_ref or "").partition("/")
    if (result["remote_tip_in_base"] and branch
            and not protected_branch(branch, base_ref)
            and f"refs/remotes/{remote_ref}" != base_ref):
        result["remote_removal_command"] = [
            "bash", str(Path(__file__).with_name("remove.sh").resolve()), "remove-remote-branch",
            str(repo), base, branch, "--remote", remote, "--expect-base", base_tip,
            "--expect-tip", result["remote_tip"]]
    return result


def stash_inventory(repo, base_tip):
    stashes = []
    for row in git(repo, "stash", "list", "--format=%gd%x09%gs").stdout.splitlines():
        stash_id, _, subject = row.partition("\t")
        match = re.match(r"(?:WIP on|On) (.+?): ", subject)
        source = match[1] if match else None
        exists = bool(source) and git(repo, "show-ref", "--verify", "--quiet",
                                      f"refs/heads/{source}", check=False).returncode == 0
        parent = git(repo, "rev-parse", "--verify", "--quiet", f"{stash_id}^1", check=False)
        stashes.append({
            "stash": stash_id, "source_branch": source, "source_branch_exists": exists,
            "source_branch_merged": merged(repo, oid(repo, f"refs/heads/{source}"), base_tip)
            if exists else None,
            "stash_parent_in_base": merged(repo, parent.stdout.strip(), base_tip)
            if parent.returncode == 0 else None,
            "decision": "KEEP: stash content is never deleted by this skill"})
    return stashes


def inspect(repo, base, declared=(), online=True):
    declared = normalize_declared(declared)
    base_tip = oid(repo, base)
    trees = worktrees(repo)
    branches = []
    base_ref = git(repo, "rev-parse", "--symbolic-full-name", base).stdout.strip()
    anchor = Path(trees[0]["worktree"]).resolve()
    removal = ["bash", str(Path(__file__).with_name("remove.sh").resolve())]
    for tree in trees:
        path = Path(tree["worktree"])
        tree["status_including_ignored"] = None
        try:
            if path.exists() and "prunable" not in tree:
                tree["status_including_ignored"] = status(path)
            tree.update(worktree_evidence(repo, tree, base_tip, anchor, declared))
        except (ValueError, OSError) as error:
            tree.update({"decision": "KEEP", "blockers": [f"inspection failed: {error}"],
                         "generated_outputs": [], "dirty_files": []})
        tree["preview_commands"] = []
        tree["removal_command"] = (removal + ["remove-worktree", str(repo), base, str(path),
                                   "--expect-base", base_tip, "--expect-tip", tree["HEAD"]]
                                   if tree["decision"] == "DELETE_CANDIDATE" else None)
        if tree["removal_command"]:
            for output in declared:
                if output not in tree.get("declared_outputs_absent", ()):
                    tree["removal_command"].extend(["--generated-output", output])
    prs, pr_source = pull_requests(repo, online)
    for row in git(repo, "for-each-ref",
                   "--format=%(refname:short)%09%(objectname)%09%(upstream:short)",
                   "refs/heads").stdout.splitlines():
        name, tip, upstream = row.split("\t")
        attached = [tree for tree in trees if tree.get("branch") == f"refs/heads/{name}"]
        evidence = integration(repo, tip, base_tip)
        blockers = [reason for tree in attached for reason in tree["blockers"]]
        if protected_branch(name, base_ref):
            blockers.append("protected/integration branch")
        if not evidence["ancestor_of_base"]:
            blockers.append("commits outside base ancestry")
        branches.append({"branch": name, "tip": tip, **evidence,
                         "decision": "KEEP" if blockers else "DELETE_CANDIDATE",
                         "blockers": list(dict.fromkeys(blockers)),
                         "removal_command": (removal + ["remove-branch", str(repo), base, name,
                                             "--expect-base", base_tip, "--expect-tip", tip]
                                             if not blockers else None),
                         "worktrees": [tree["worktree"] for tree in attached],
                         "remote": remote_evidence(repo, base, name, upstream, base_tip,
                                                   base_ref, prs)})
    return {"repo": str(repo), "base": base, "base_tip": base_tip,
            "snapshot": "local refs; approved worktree removal includes generated outputs; verify ownership",
            "branches": branches, "worktrees": trees,
            "sibling_directories": sibling_inventory(anchor, trees),
            "pull_request_source": pr_source,
            "stashes": stash_inventory(repo, base_tip),
            "current_status_including_ignored": status(repo)}


def check_base(repo, base, expected):
    actual = oid(repo, base)
    if actual != expected:
        raise ValueError("Base changed; inspect and propose again")
    return actual


def remove_branch(repo, args):
    base_tip = check_base(repo, args.base, args.expect_base)
    name = args.target
    base_ref = git(repo, "rev-parse", "--symbolic-full-name", args.base).stdout.strip()
    if protected_branch(name, base_ref):
        raise ValueError("Protected/integration branch")
    tip = oid(repo, f"refs/heads/{name}")
    if tip != args.expect_tip or not merged(repo, tip, base_tip):
        raise ValueError("Branch changed or is not integrated into the verified base")
    if any(tree.get("branch") == f"refs/heads/{name}" for tree in worktrees(repo)):
        raise ValueError("Branch is checked out; resolve its worktree first")
    # Native -d adds Git's own merge and worktree checks. Never escalate to -D.
    return git(repo, "branch", "-d", "--", name).stdout.strip()


def github_slug(repo, remote):
    url = git(repo, "remote", "get-url", "--", remote).stdout.strip()
    match = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?/?$", url)
    if not match:
        raise ValueError("Remote is not a GitHub repository; use --method push")
    return f"{match[1]}/{match[2]}"


def remove_remote_branch(repo, args):
    """Approval-gated remote deletion; verifies the live remote tip first."""
    base_tip = check_base(repo, args.base, args.expect_base)
    name, remote = args.target, args.remote
    base_ref = git(repo, "rev-parse", "--symbolic-full-name", args.base).stdout.strip()
    default = git(repo, "symbolic-ref", "--quiet", f"refs/remotes/{remote}/HEAD", check=False)
    if (protected_branch(name, base_ref) or base_ref == f"refs/remotes/{remote}/{name}"
            or default.stdout.strip() == f"refs/remotes/{remote}/{name}"):
        raise ValueError("Protected/integration/default remote branch")
    live = git(repo, "ls-remote", "--heads", "--", remote, f"refs/heads/{name}").stdout.split()
    if not live or live[0] != args.expect_tip:
        raise ValueError("Remote branch is missing or changed; inspect and propose again")
    if git(repo, "cat-file", "-e", f"{args.expect_tip}^{{commit}}", check=False).returncode:
        raise ValueError("Remote tip is not available locally; fetch and inspect again")
    if not merged(repo, args.expect_tip, base_tip):
        raise ValueError("Remote tip is not an ancestor of the verified base")
    if args.method == "api":
        # The API avoids local pre-push hooks; never bypass hooks with --no-verify.
        slug = args.github_repo or github_slug(repo, remote)
        try:
            result = subprocess.run(
                ["gh", "api", "-X", "DELETE", f"repos/{slug}/git/refs/heads/{name}"],
                cwd=repo, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ValueError(f"gh unavailable ({type(error).__name__}); retry with --method push")
        if result.returncode:
            raise ValueError("GitHub API deletion failed; check gh authentication and permissions")
    else:
        # Lease makes deletion conditional on the approved tip. Hooks still run.
        git(repo, "push", f"--force-with-lease=refs/heads/{name}:{args.expect_tip}",
            "--", remote, f":refs/heads/{name}")
    git(repo, "update-ref", "-d", f"refs/remotes/{remote}/{name}", args.expect_tip, check=False)
    return f"Removed remote branch {remote}/{name} at {args.expect_tip}"


def remove_worktree(repo, args):
    base_tip = check_base(repo, args.base, args.expect_base)
    trees = worktrees(repo)
    requested = Path(args.target)
    if requested.is_symlink():
        raise ValueError("Use the registered worktree path, not a symlink")
    matches = [t for t in trees if Path(t["worktree"]).resolve() == requested.resolve()]
    if len(matches) != 1:
        raise ValueError("Target is not an exact registered worktree path")
    tree = matches[0]
    target = Path(tree["worktree"])
    if (target.resolve() in {repo, Path(trees[0]["worktree"]).resolve()}
            or Path.cwd().resolve().is_relative_to(target.resolve())
            or "locked" in tree or "prunable" in tree):
        raise ValueError("Current, primary, locked or missing worktree is protected")
    tip = oid(target, "HEAD")
    if tip != args.expect_tip or not merged(repo, tip, base_tip):
        raise ValueError("Worktree changed or contains unintegrated commits")
    evidence = worktree_evidence(repo, tree, base_tip, Path(trees[0]["worktree"]).resolve(),
                                 normalize_declared(args.generated_output))
    if evidence["blockers"]:
        raise ValueError("; ".join(evidence["blockers"]))
    for output in evidence["generated_outputs"]:
        literal = generated_entries(target, output["path"], output["reason"])
        git(target, "clean", "-fdx", "--", literal)
    if status(target):
        raise ValueError("Worktree changed or Git retained local data")
    git(repo, "worktree", "remove", "--", str(target))
    return f"Removed worktree {target}"


def artifact(repo, name):
    path = Path(name)
    path = path if path.is_absolute() else repo / path
    # Reject symlinks before resolve, including intermediate components.
    path = Path(os.path.abspath(path))
    anchor = next((p for p in (path, *path.parents) if p.resolve() == repo), None)
    if anchor is None or path == anchor:
        raise ValueError("Artifact must be a strict descendant of this worktree")
    for parent in (path, *path.parents):
        if parent == anchor:
            break
        if parent.is_symlink():
            raise ValueError("Symlink artifacts/ancestors are not supported")
    path = repo / path.relative_to(anchor)
    if not path.exists():
        raise ValueError("Artifact is missing")
    relative = path.relative_to(repo).as_posix()
    allow_links = generated_reason(repo, relative, Path(worktrees(repo)[0]["worktree"]).resolve())
    if git(repo, "ls-files", "-z", "--", f":(literal){relative}").stdout:
        raise ValueError("Tracked content requires a separate reviewed source change")
    digest = hashlib.sha256()
    count = 0
    paths = [path]
    if path.is_dir():
        for directory, dirs, files in os.walk(path, followlinks=False):
            paths.extend(Path(directory) / name for name in dirs + files)
    for entry in sorted(paths):
        parts = entry.relative_to(repo).parts
        if any(p in {".git", ".ssh", ".aws", ".claude", ".agents"}
               or p == ".env" or p.startswith(".env.") for p in parts):
            raise ValueError("Protected metadata/credential path inside artifact")
        link = entry.is_symlink()
        if link and not allow_links:
            raise ValueError("Symlinks are allowed only inside recognized generated outputs")
        if not link and not (entry.is_dir() or entry.is_file()):
            raise ValueError("Special files inside artifacts are protected")
        contents = hashlib.sha256()
        if link:
            contents.update(os.fsencode(os.readlink(entry)))
        elif entry.is_file():
            count += 1
            with entry.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    contents.update(chunk)
        metadata = [entry.relative_to(path.parent).as_posix(),
                    "symlink" if link else "file" if entry.is_file() else "directory",
                    entry.lstat().st_mode, contents.hexdigest()]
        digest.update(json.dumps(metadata, ensure_ascii=True).encode() + b"\n")
    return path, relative, digest.hexdigest(), count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("inspect")
    scan.add_argument("repo")
    scan.add_argument("base")
    scan.add_argument("--generated-output", action="append", default=[])
    scan.add_argument("--offline", action="store_true",
                      help="skip optional gh pull-request evidence")
    for name in ("branch", "worktree", "remote-branch"):
        delete = commands.add_parser(f"remove-{name}")
        delete.add_argument("repo")
        delete.add_argument("base")
        delete.add_argument("target")
        delete.add_argument("--expect-base", required=True)
        delete.add_argument("--expect-tip", required=True)
        if name == "worktree":
            delete.add_argument("--generated-output", action="append", default=[])
        if name == "remote-branch":
            delete.add_argument("--remote", default="origin")
            delete.add_argument("--method", choices=("api", "push"), default="api")
            delete.add_argument("--github-repo", help="owner/name; default: parsed from remote")
    for name in ("preview-artifact", "remove-artifact"):
        item = commands.add_parser(name)
        item.add_argument("repo")
        item.add_argument("target")
        if name == "remove-artifact":
            item.add_argument("--expect-sha", required=True)
    args = parser.parse_args()
    repo = root(args.repo)
    if args.command == "inspect":
        output = inspect(repo, args.base, args.generated_output, not args.offline)
    elif args.command == "remove-branch":
        output = remove_branch(repo, args)
    elif args.command == "remove-worktree":
        output = remove_worktree(repo, args)
    elif args.command == "remove-remote-branch":
        output = remove_remote_branch(repo, args)
    else:
        path, relative, digest, count = artifact(repo, args.target)
        literal = f":(literal){relative}"
        if args.command == "preview-artifact":
            output = {"path": str(path), "sha256": digest, "files": count,
                      "git_dry_run": git(repo, "clean", "-ndx", "--", literal).stdout}
        else:
            if digest != args.expect_sha:
                raise ValueError("Artifact changed; preview and propose again")
            output = git(repo, "clean", "-fdx", "--", literal).stdout
            if path.exists():
                raise ValueError("Git retained the artifact; do not force removal")
    print(json.dumps(output, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        print(f"Cleanup refused: {error}", file=sys.stderr)
        sys.exit(1)
