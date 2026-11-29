"""Task bookkeeping for one canonical execution ledger (Python 3, POSIX)."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import subprocess
import uuid


STATES = {"pending", "in_progress", "done"}
BEADS_STATES = {"open": "pending", "in_progress": "in_progress", "closed": "done"}
STALE = "Beads task status is stale; run ledger sync."


def instant(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)", value
    ):
        raise ValueError("timestamp must be ISO-8601 with an offset")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("timestamp must include an offset")
    return parsed


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def nonempty(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read(path):
    def reject_constant(value):
        raise ValueError(f"invalid JSON constant: {value}")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def file_path(value):
    path = Path(os.path.abspath(value))
    # Canonical parent paths make cooperative lock identities stable across aliases.
    path = path.parent.resolve() / path.name
    if path.is_symlink():
        raise ValueError(f"refusing symlink file: {path}")
    if path.exists() and not path.is_file():
        raise ValueError(f"not a regular file: {path}")
    return path


@contextmanager
def locked(path):
    lock = path.with_name(path.name + ".lock")
    descriptor = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)
    # Keep the lock inode: unlinking it can allow concurrent writers on two inodes.


def write(path, value):
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            if path.exists():
                os.fchmod(output.fileno(), path.stat().st_mode & 0o777)
            json.dump(value, output, indent=2, ensure_ascii=False, allow_nan=False)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def validate_tasks(tasks, updated, schema=1):
    if not isinstance(tasks, list):
        raise ValueError("tasks must be an array")
    ids, dashboard_ids, beads_ids = set(), set(), set()
    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError("each task must be an object")
        for field in ("unit_id", "title"):
            nonempty(task.get(field), field)
        unit = task["unit_id"]
        dashboard_id = task.get("dashboard_id", unit)
        nonempty(dashboard_id, "dashboard_id")
        if unit in ids or dashboard_id in dashboard_ids:
            raise ValueError("duplicate task unit_id or dashboard_id")
        ids.add(unit)
        dashboard_ids.add(dashboard_id)
        state = task.get("status")
        if schema == 2 and "status" in task:
            raise ValueError(f"{unit}: schema 2 task status belongs to Beads")
        if schema == 1 and state not in STATES:
            raise ValueError(f"{unit}: invalid task status")
        if schema == 2:
            nonempty(task.get("beads_id"), "beads_id")
            if task["beads_id"] in beads_ids:
                raise ValueError("duplicate reserved Beads IDs")
            beads_ids.add(task["beads_id"])
            if "retired" in task and not isinstance(task["retired"], bool):
                raise ValueError("retired must be a boolean")
        start, finish = task.get("started_at"), task.get("completed_at")
        for value in (start, finish):
            if value is not None and instant(value) > updated:
                raise ValueError(f"{unit}: timestamp later than updated_at")
        if start and finish and instant(finish) < instant(start):
            raise ValueError(f"{unit}: completion precedes start")
        if state == "pending" and (start is not None or finish is not None):
            raise ValueError(f"{unit}: pending task cannot have timestamps")
        if state == "in_progress" and finish is not None:
            raise ValueError(f"{unit}: open task cannot have completion time")


def validate(ledger):
    if not isinstance(ledger, dict) or ledger.get("ledger_schema") not in (1, 2):
        raise ValueError("expected ledger_schema 1 or 2 JSON object")
    updated = instant(ledger.get("updated_at"))
    validate_tasks(ledger.get("tasks"), updated, ledger["ledger_schema"])
    if not isinstance(ledger.get("history"), list):
        raise ValueError("history must be an array")
    target = ledger.get("dashboard_path")
    if target is not None and (not isinstance(target, str) or not Path(target).is_absolute()):
        raise ValueError("dashboard_path must be null or an absolute path")


def projected_tasks(ledger, statuses=None):
    tasks = {}
    for task in ledger["tasks"]:
        if task.get("retired"):
            continue
        title = task["title"].strip()
        # The dashboard's JavaScript schema measures strings in UTF-16 code units.
        encoded = title.encode("utf-16-le")
        summary = title if len(encoded) <= 400 else encoded[:398].decode("utf-16-le", errors="ignore") + "…"
        state = statuses[task["unit_id"]] if statuses is not None else task["status"]
        item = {"status": state, "summary": summary}
        for field in ("started_at", "completed_at"):
            if task.get(field) is not None:
                item[field] = task[field]
        tasks[task.get("dashboard_id", task["unit_id"])] = item
    return tasks


def project(ledger, ledger_path, statuses=None, stale=False):
    if ledger.get("dashboard_path") is None:
        return
    target = file_path(ledger["dashboard_path"])
    if target == ledger_path or target == ledger_path.with_name(ledger_path.name + ".lock"):
        raise ValueError("dashboard and ledger paths must differ")
    with locked(target):
        file_path(target)
        flow = read(target)
        if not isinstance(flow, dict) or flow.get("schema") != 1 or not isinstance(flow.get("tasks"), dict):
            raise ValueError("dashboard must be an existing schema-1 FLOW.json with tasks")
        updated = max(instant(flow.get("updated_at")), instant(ledger["updated_at"]), instant(now()))
        # The ledger owns the entire task projection, not review/phase/provider state.
        if stale or ledger["ledger_schema"] == 2:
            text = flow.get("next", "")
            if not isinstance(text, str):
                raise ValueError("dashboard next must be a string")
            clean = "".join(line for line in text.splitlines(keepends=True) if line.rstrip("\r\n") != STALE)
            flow["next"] = STALE + "\n" + clean if stale else clean
        if not stale:
            flow["tasks"] = projected_tasks(ledger, statuses)
        flow["updated_at"] = updated.isoformat().replace("+00:00", "Z")
        write(target, flow)


def task_by_id(ledger, unit):
    for task in ledger["tasks"]:
        if task["unit_id"] == unit:
            return task
    raise ValueError(f"unknown task: {unit}")


def transition(ledger, args, timestamp):
    command = args.command
    if command == "add":
        if any(task["unit_id"] == args.unit for task in ledger["tasks"]):
            raise ValueError(f"task already exists: {args.unit}")
        task = {"unit_id": args.unit, "title": args.title, "status": "pending",
                "started_at": None, "completed_at": None, "report_refs": [], "accepted_state_ref": None}
        if args.dashboard_id:
            task["dashboard_id"] = args.dashboard_id
        ledger["tasks"].append(task)
        return True
    task = task_by_id(ledger, args.unit)
    state = task["status"]
    if command == "start":
        if state == "in_progress":
            return False
        if state != "pending":
            raise ValueError("completed task requires explicit reopen")
        task.update(status="in_progress", started_at=timestamp)
    elif command == "complete":
        if state == "done":
            return False
        if state != "in_progress":
            raise ValueError("start task before completing it")
        task.update(status="done", completed_at=timestamp)
        task["accepted_state_ref"] = args.evidence
    elif command == "reopen":
        if state == "in_progress":
            return False
        if state != "done":
            raise ValueError("only a completed task can reopen")
        task.update(status="in_progress", completed_at=None, accepted_state_ref=None)
    elif command == "recover-time":
        instant(args.at)
        if task.get(args.field) == args.at:
            return False
        if task.get(args.field) is not None:
            raise ValueError("recovery cannot overwrite a recorded timestamp")
        task[args.field] = args.at
    return True


def discovery_binding(context):
    """Read the single machine-readable execution binding in DISCOVERY.md."""
    context = Path(context).resolve()
    discovery = context / "DISCOVERY.md"
    bindings = []
    for block in re.findall(r"^```json\s*\n(.*?)^```\s*$", discovery.read_text(), re.M | re.S):
        value = json.loads(block, object_pairs_hook=unique_object)
        if isinstance(value, dict) and "execution" in value:
            bindings.append(value["execution"])
    if len(bindings) != 1 or not isinstance(bindings[0], dict):
        raise ValueError("DISCOVERY.md requires one JSON execution binding")
    binding = bindings[0]
    if binding.get("mode") != "beads":
        raise ValueError("formal execution requires Beads mode")
    for key in ("checkout", "workspace", "ledger_path", "prefix", "flow_id"):
        nonempty(binding.get(key), key)
    for key in ("checkout", "workspace", "ledger_path"):
        if not Path(binding[key]).is_absolute() or str(Path(binding[key]).resolve()) != binding[key]:
            raise ValueError(f"execution {key} must be a canonical absolute path")
    expected = Path(binding["checkout"]) / ".planning/drafts" / binding["flow_id"]
    if expected != context or not (context / "PLAN.md").is_file():
        raise ValueError("context is not the canonical draft in the permanent checkout")
    if not (Path(binding["checkout"]) / ".git").is_dir():
        raise ValueError("checkout must be the permanent non-bare Git checkout, not a linked worktree")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", binding["prefix"]):
        raise ValueError("invalid Beads prefix")
    return binding


def associated_formal(ledger, path):
    """Find formal artifacts even when a caller omits explicit context."""
    if any(key in ledger for key in ("formal_context", "beads")) or ledger.get("ledger_schema") == 2:
        return True
    candidates = []
    if ledger.get("dashboard_path"):
        candidates.append(Path(ledger["dashboard_path"]).parent)
    plan = ledger.get("authority", {}).get("plan_ref", "")
    if isinstance(plan, str) and Path(plan.split("#", 1)[0]).is_absolute():
        candidates.append(Path(plan.split("#", 1)[0]).parent)
    for candidate in candidates:
        if (candidate / "DISCOVERY.md").exists() and (candidate / "PLAN.md").exists():
            return True
    roots = [Path.cwd(), *path.parents]
    git_environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    result = subprocess.run(["git", "worktree", "list", "--porcelain"], env=git_environment,
                            capture_output=True, text=True, check=False)
    if result.returncode == 0:
        roots += [Path(line[9:]) for line in result.stdout.splitlines() if line.startswith("worktree ")]
    for root in roots:
        drafts = root / ".planning/drafts"
        if drafts.is_dir():
            for discovery in drafts.glob("*/DISCOVERY.md"):
                if str(path) in discovery.read_text():
                    return True
                dashboard = discovery.parent / "FLOW.json"
                if dashboard.exists() and str(path) in dashboard.read_text():
                    return True
    return False


def formal_boundary(args, ledger):
    if args.context is None:
        association = dict(ledger)
        if args.command == "init" and args.flow:
            association["dashboard_path"] = str(args.flow)
        if associated_formal(association, args.ledger):
            raise ValueError("formal ledger mutation requires --context and a matching Beads binding")
        return None
    binding = discovery_binding(args.context)
    if Path(binding["ledger_path"]) != args.ledger:
        raise ValueError("context refers to a different canonical ledger")
    if args.command != "init":
        if ledger.get("ledger_schema") != 2:
            raise ValueError("legacy formal ledgers are read-only")
        if ledger.get("beads") != binding or ledger.get("formal_context") != str(args.context.resolve()):
            raise ValueError("formal ledger binding differs from DISCOVERY.md")
        if ledger.get("dashboard_path") != str(args.context.resolve() / "FLOW.json"):
            raise ValueError("formal dashboard binding differs from the canonical draft")
    return binding


def approved(ledger):
    gate = ledger.get("gate", {})
    review = gate.get("plan_review", {})
    if gate.get("status") != "APPROVED" or review.get("verdict") != "APPROVED":
        raise ValueError("current independent plan gate must be APPROVED")
    nonempty(gate.get("cycle_id"), "gate cycle_id")
    if gate.get("round") not in (1, 2):
        raise ValueError("gate round must be 1 or 2")
    revision = ledger.get("semantic_revision")
    nonempty(revision, "semantic_revision")
    if review.get("semantic_revision") != revision or any(
        review.get(key) != gate.get(key) for key in ("cycle_id", "round")
    ):
        raise ValueError("plan review tuple does not match the current gate")
    nonempty(ledger.get("execution_authorization"), "execution_authorization")


def beads_route(workspace, *, for_write):
    storage = workspace / ".beads"
    if not storage.is_dir() or storage.is_symlink() or (storage / "redirect").exists():
        raise ValueError("pinned local Beads storage is missing, redirected or symlinked")
    metadata = read(file_path(storage / "metadata.json"))
    if metadata.get("dolt_mode") != "embedded" or metadata.get("backend") != "dolt":
        raise ValueError("Beads correlation is verified only for the embedded local route")
    database = metadata.get("dolt_database")
    if (not isinstance(database, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", database)
        or database == "beads_global"
        or storage not in (storage / "embeddeddolt" / database).resolve().parents):
        raise ValueError("embedded database escapes pinned storage or selects the global database")
    file_path(storage / "config.yaml")
    # Do not inherit ambient database, credential, remote, actor or client switches.
    environment = {key: os.environ[key] for key in ("PATH", "HOME", "USER", "SYSTEMROOT") if key in os.environ}
    environment.update(BEADS_DIR=str(storage), BD_NON_INTERACTIVE="1",
                       BD_DISABLE_METRICS="1", DOLT_METRICS_DISABLED="1",
                       BD_BACKUP_ENABLED="false", BD_EXPORT_AUTO="false",
                       BD_DOLT_LOCAL_ONLY="true",
                       XDG_CONFIG_HOME=str(storage / "runtime/config"),
                       XDG_DATA_HOME=str(storage / "runtime/data"),
                       XDG_STATE_HOME=str(storage / "runtime/state"))
    command = ["bd", "--sandbox", "--json", "--dolt-auto-commit", "on"]
    inspection = [*command, "--readonly"]
    context = subprocess.run([*inspection, "context"], cwd=workspace, env=environment,
                             capture_output=True, text=True, check=False, timeout=30)
    if context.returncode:
        raise ValueError(f"cannot verify effective Beads workspace: {context.stdout.strip()} {context.stderr.strip()}")
    route = json.loads(context.stdout)
    if (route.get("is_redirected") or route.get("dolt_mode") != "embedded"
        or route.get("beads_dir") != str(storage) or route.get("repo_root") != str(workspace)
        or route.get("database") != metadata.get("dolt_database")):
        raise ValueError("effective Beads route differs from pinned local storage")
    if for_write:
        for key, expected in (("backup.enabled", False), ("export.auto", False), ("dolt.local-only", True)):
            setting = subprocess.run([*inspection, "config", "get", key], cwd=workspace,
                                     env=environment, capture_output=True, text=True, check=False, timeout=30)
            if setting.returncode:
                raise ValueError(f"cannot verify safe Beads setting: {key}")
            config = json.loads(setting.stdout)
            value = config.get("effective", config.get("value"))
            if value is not expected and value != str(expected).lower():
                raise ValueError(f"Beads must report {key}={str(expected).lower()} for this invocation")
    return command, environment


def beads_call(binding, *arguments, actor=None, readonly=True):
    workspace = Path(binding["workspace"])
    command, environment = beads_route(workspace, for_write=not readonly)
    if readonly:
        command.append("--readonly")
    if actor:
        command += ["--actor", actor]
    result = subprocess.run([*command, *arguments], cwd=workspace, env=environment,
                            capture_output=True, text=True, check=False, timeout=30)
    if result.returncode:
        raise ValueError(f"Beads command failed ({result.returncode}): {result.stderr.strip()}")
    return json.loads(result.stdout, object_pairs_hook=unique_object)


def issue_snapshot(ledger, task):
    binding = ledger["beads"]
    issue_id = task["beads_id"]
    issue = beads_call(binding, "show", issue_id)
    events = beads_call(binding, "history", issue_id, "--events")
    again = beads_call(binding, "show", issue_id)
    if issue != again or not isinstance(issue, list) or len(issue) != 1:
        raise ValueError("Beads changed during read; retry sync")
    issue = issue[0]
    identity = {"flow_id": binding["flow_id"], "unit_id": task["unit_id"]}
    if issue.get("id") != issue_id or issue.get("metadata", {}).get("executor_identity") != identity:
        raise ValueError(f"{issue_id}: Beads identity mismatch")
    if issue.get("status") not in BEADS_STATES:
        raise ValueError(f"{issue_id}: unsupported Beads status")
    if not isinstance(events, list):
        raise ValueError("Beads transition history unavailable")
    transitions = {}
    for event in events:
        if event.get("issue_id") != issue_id:
            raise ValueError("Beads event issue mismatch")
        if event.get("event_type") not in ("closed", "reopened", "status_changed"):
            continue
        event_id = event.get("id")
        nonempty(event_id, "Beads event ID")
        if event_id in transitions:
            raise ValueError("duplicate Beads transition ID")
        old = json.loads(event["old_value"])
        new = json.loads(event["new_value"])
        transitions[event_id] = {"actor": event["actor"], "from": old["status"], "to": new["status"]}
    return issue, transitions


def active_tasks(ledger):
    return [task for task in ledger["tasks"] if not task.get("retired")]


def verify_registered_issue(ledger, task, issue):
    ids = {item["unit_id"]: item["beads_id"] for item in active_tasks(ledger)}
    if not task["beads_id"].startswith(ledger["beads"]["prefix"] + "-"):
        raise ValueError("reserved ID differs from the pinned issue prefix")
    for field in ("title", "description", "acceptance"):
        nonempty(task.get(field), field)
        issue_field = "acceptance_criteria" if field == "acceptance" else field
        if issue.get(issue_field) != task[field]:
            raise ValueError(f"{task['unit_id']}: registered {field} differs from approved task")
    dependencies = task.get("dependencies", [])
    if not isinstance(dependencies, list) or any(unit not in ids or unit == task["unit_id"] for unit in dependencies):
        raise ValueError("invalid active dependency graph")
    actual = {(edge.get("id"), edge.get("dependency_type")) for edge in issue.get("dependencies", [])}
    expected = {(ids[unit], "blocks") for unit in dependencies}
    if actual != expected:
        raise ValueError(f"{task['unit_id']}: registered dependency graph differs")


def verified_statuses(ledger):
    if ledger.get("registration_pending") or ledger.get("registered_revision") != ledger.get("semantic_revision"):
        raise ValueError("current revision is not fully registered")
    if ledger.get("registered_graph") != registration_graph(ledger):
        raise ValueError("task graph differs from the registered revision")
    statuses = {}
    for task in active_tasks(ledger):
        issue, events = issue_snapshot(ledger, task)
        verify_registered_issue(ledger, task, issue)
        verify_acceptance(task, issue, events)
        statuses[task["unit_id"]] = BEADS_STATES[issue["status"]]
    return statuses


def verify_acceptance(task, issue, events):
    accepted = task.get("accepted_close")
    if issue["status"] == "closed" or task.get("accepted_state_ref") or accepted:
        if (issue["status"] != "closed" or not task.get("accepted_state_ref") or not accepted
            or accepted.get("events") != events
            or accepted.get("transition_id") not in events
            or events[accepted["transition_id"]]["to"] != "closed"):
            raise ValueError(f"{task['unit_id']}: close differs from accepted transition")


def registration_graph(ledger):
    fields = ("unit_id", "beads_id", "title", "description", "acceptance", "dependencies", "retired")
    return [{field: task.get(field) for field in fields} for task in ledger["tasks"]]


def record(ledger, path, action, timestamp, **fields):
    ledger["updated_at"] = timestamp
    ledger["history"].append({"at": timestamp, "action": action, **fields})
    validate(ledger)
    write(path, ledger)


def resolve_operation(ledger, path, retry=False):
    operation = ledger.get("pending_operation")
    if not operation:
        return False
    task = task_by_id(ledger, operation["unit"])
    if (operation["beads_id"] != task["beads_id"] or operation["semantic_revision"] != ledger.get("semantic_revision")
        or ledger.get("registered_graph") != registration_graph(ledger) or ledger.get("registration_pending")):
        raise ValueError("pending operation binding or registered revision changed")
    issue, events = issue_snapshot(ledger, task)
    verify_registered_issue(ledger, task, issue)
    previous = operation["events"]
    extra = {key: value for key, value in events.items() if key not in previous}
    if any(events.get(key) != value for key, value in previous.items()):
        raise ValueError("Beads transition history changed or disappeared")
    if not extra and issue["status"] == operation["from"]:
        if not retry:
            raise ValueError("pending operation has not written; retry its original lifecycle command")
        # Only an unwritten intent needs fresh prerequisites; confirmed writes
        # must remain recoverable without replaying their external mutation.
        statuses = verified_statuses(ledger)
        if operation["action"] == "start" and any(statuses[unit] != "done" for unit in task.get("dependencies", [])):
            raise ValueError("task dependencies do not have accepted completion")
        try:
            beads_call(ledger["beads"], "update", task["beads_id"], "--if-status", operation["from"],
                       "--status", operation["to"], actor=operation["id"], readonly=False)
        except (OSError, ValueError, subprocess.SubprocessError):
            # A lost response may follow a committed write. Always read back first.
            pass
        return resolve_operation(ledger, path)
    expected = {"actor": operation["id"], "from": operation["from"], "to": operation["to"]}
    if len(extra) != 1 or next(iter(extra.values())) != expected or issue["status"] != operation["to"]:
        raise ValueError("pending operation conflicts with current Beads transition")
    transition_id = next(iter(extra))
    action = operation["action"]
    if action == "start":
        task["started_at"] = task.get("started_at") or operation["at"]
    elif action == "complete":
        task.update(completed_at=operation["at"], accepted_state_ref=operation["evidence"],
                    accepted_close={"transition_id": transition_id, "events": events})
    elif action == "reopen":
        task.update(completed_at=None, accepted_state_ref=None)
        task.pop("accepted_close", None)
    del ledger["pending_operation"]
    record(ledger, path, action, now(), unit=task["unit_id"], operation_id=operation["id"],
           evidence=operation.get("evidence"), event_at=operation["at"], beads_transition=transition_id)
    return True


def formal_run(args, ledger, path, timestamp):
    """Formal status is read from Beads; this ledger retains evidence only."""
    if args.command == "prepare-registration":
        approved(ledger)
        if ledger.get("pending_operation"):
            raise ValueError("resolve pending lifecycle operation before registration")
        project(ledger, path, stale=True)
        if ledger.get("registration_pending") != ledger["semantic_revision"]:
            ledger["registration_pending"] = ledger["semantic_revision"]
            record(ledger, path, args.command, timestamp, evidence=args.evidence)
        return
    if args.command == "register":
        approved(ledger)
        repeated = (not ledger.get("registration_pending") and
                    ledger.get("registered_revision") == ledger["semantic_revision"] and
                    ledger.get("registered_graph") == registration_graph(ledger))
        if not repeated and ledger.get("registration_pending") != ledger["semantic_revision"]:
            raise ValueError("prepare-registration is required before registration or amendment writes")
        for task in ledger["tasks"]:
            issue, _ = issue_snapshot(ledger, task)
            if task.get("retired"):
                if issue["status"] != "closed":
                    raise ValueError("retired task must be non-actionable (closed)")
                continue
            verify_registered_issue(ledger, task, issue)
        # A cycle cannot drive an executable task order, even if every edge exists.
        remaining = {task["unit_id"]: set(task.get("dependencies", [])) for task in active_tasks(ledger)}
        while remaining:
            ready = {unit for unit, dependencies in remaining.items() if not dependencies}
            if not ready:
                raise ValueError("approved dependency graph contains a cycle")
            remaining = {unit: dependencies - ready for unit, dependencies in remaining.items() if unit not in ready}
        if repeated:
            return
        ledger["registered_revision"] = ledger["semantic_revision"]
        ledger["registered_graph"] = registration_graph(ledger)
        del ledger["registration_pending"]
        record(ledger, path, "register", timestamp, evidence=args.evidence)
        return
    if args.command == "add":
        raise ValueError("formal task changes require an approved revision and registration")
    if args.command == "start":
        nonempty(getattr(args, "evidence", None), "dispatch evidence")
    operation = ledger.get("pending_operation")
    if operation:
        same = args.command == operation["action"] and getattr(args, "unit", None) == operation["unit"]
        if args.command != "sync" and not same:
            raise ValueError("resolve the pending operation before another lifecycle mutation")
        if same and getattr(args, "evidence", None) != operation.get("evidence"):
            raise ValueError("retry evidence differs from pending operation")
        # A retry that can write still requires current authority and durable notice.
        if same:
            approved(ledger)
            project(ledger, path, stale=True)
        resolve_operation(ledger, path, retry=same)
        return
    statuses = verified_statuses(ledger)
    if args.command == "sync":
        return
    approved(ledger)
    task = task_by_id(ledger, args.unit)
    if task.get("retired"):
        raise ValueError("retired task cannot mutate")
    state = statuses[args.unit]
    if args.command == "recover-time":
        instant(args.at)
        if state == "pending" or (args.field == "completed_at" and state != "done"):
            raise ValueError("recovered timestamp conflicts with current Beads status")
        if task.get(args.field) == args.at:
            return
        if task.get(args.field) is not None:
            raise ValueError("recovery cannot overwrite a recorded timestamp")
        task[args.field] = args.at
        record(ledger, path, args.command, timestamp, unit=args.unit, evidence=args.evidence)
        return
    transitions = {"start": ("pending", "open", "in_progress"),
                   "complete": ("in_progress", "in_progress", "closed"),
                   "reopen": ("done", "closed", "in_progress")}
    expected_state, original, target = transitions[args.command]
    if (args.command in ("start", "reopen") and state == "in_progress") or (args.command == "complete" and state == "done"):
        if not task.get("started_at"):
            raise ValueError("in-progress Beads status has no recorded dispatch evidence")
        if args.command == "complete" and args.evidence != task.get("accepted_state_ref"):
            raise ValueError("completion retry evidence differs from accepted evidence")
        return
    if state != expected_state:
        raise ValueError("invalid formal lifecycle transition")
    if args.command == "start" and any(statuses[unit] != "done" for unit in task.get("dependencies", [])):
        raise ValueError("task dependencies do not have accepted completion")
    issue, events = issue_snapshot(ledger, task)
    verify_acceptance(task, issue, events)
    if issue["status"] != original:
        raise ValueError("Beads status changed before mutation")
    project(ledger, path, stale=True)
    ledger["pending_operation"] = {"id": "ledger-" + uuid.uuid4().hex, "action": args.command,
        "unit": args.unit, "beads_id": task["beads_id"], "from": original, "to": target,
        "at": timestamp, "evidence": getattr(args, "evidence", None), "events": events,
        "semantic_revision": ledger["semantic_revision"]}
    write(path, ledger)
    resolve_operation(ledger, path, retry=True)


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--ledger", type=file_path, help="required for ledger commands")
    cli.add_argument("--context", type=Path, help="canonical formal draft directory; never the standalone --flow projection")
    commands = cli.add_subparsers(dest="command", required=True)
    preflight = commands.add_parser("preflight", help="check an existing Beads workspace without writing")
    preflight.add_argument("workspace", type=Path)
    init = commands.add_parser("init", help="initialize from a reviewed JSON seed; never overwrite")
    init.add_argument("--seed", required=True, type=file_path)
    init.add_argument("--flow", type=file_path)
    init.add_argument("--history", type=file_path)
    add = commands.add_parser("add")
    add.add_argument("unit")
    add.add_argument("--title", required=True)
    add.add_argument("--dashboard-id")
    for name in ("start", "complete", "reopen", "recover-time"):
        sub = commands.add_parser(name)
        sub.add_argument("unit")
        if name == "start":
            sub.add_argument("--evidence", default=argparse.SUPPRESS, help="required dispatch pointer for formal flows")
        else:
            sub.add_argument("--evidence", required=True)
        if name == "recover-time":
            sub.add_argument("--field", choices=("started_at", "completed_at"), required=True)
            sub.add_argument("--at", required=True)
    commands.add_parser("sync", help="repair optional dashboard projection without changing task times")
    commands.add_parser("check", help="validate canonical task metadata without writing")
    for name in ("prepare-registration", "register"):
        sub = commands.add_parser(name)
        sub.add_argument("--evidence", required=True)
    return cli


def run(args):
    path = args.ledger
    if args.command == "preflight":
        if path is not None or args.context is not None:
            raise ValueError("preflight takes a workspace without --ledger or --context")
        beads_route(args.workspace.resolve(strict=True), for_write=True)
        print("OK Beads workspace (isolated guarded writes)")
        return
    if path is None:
        raise ValueError("--ledger is required for ledger commands")
    if args.command == "check":
        ledger = read(path)
        validate(ledger)
        if ledger["ledger_schema"] == 2:
            if args.context:
                formal_boundary(args, ledger)
            # Inspection works offline. Use sync for live Beads consistency checks.
            print("OK ledger (schema 2 metadata; live Beads status not checked)")
            return
        if ledger.get("dashboard_path"):
            flow = read(file_path(ledger["dashboard_path"]))
            if not isinstance(flow, dict) or flow.get("schema") != 1:
                raise ValueError("dashboard must be schema 1")
            if flow.get("tasks") != projected_tasks(ledger):
                raise ValueError("dashboard task projection differs; run sync")
            if instant(flow.get("updated_at")) < instant(ledger["updated_at"]):
                raise ValueError("dashboard timestamp is stale; run sync")
        print("OK ledger")
        return
    with locked(path):
        # Recheck under the lock; refuse symlink targets introduced before acquisition.
        file_path(path)
        timestamp = now()
        if hasattr(args, "evidence"):
            nonempty(args.evidence, "evidence")
        if args.command == "init":
            if path.exists():
                raise ValueError("ledger already exists")
            ledger = read(args.seed)
            if not isinstance(ledger, dict):
                raise ValueError("seed must be a JSON object")
            binding = formal_boundary(args, ledger)
            if args.flow == path or args.history == path or (args.history and args.flow == args.history):
                raise ValueError("ledger, dashboard and legacy history paths must differ")
            if args.history and not args.history.is_file():
                raise ValueError("legacy history file is missing")
            ledger.update(ledger_schema=2 if binding else 1, updated_at=timestamp,
                          dashboard_path=str(args.flow) if args.flow else None)
            if binding:
                if ledger.get("gate", {}).get("status") != "PENDING":
                    raise ValueError("initialize formal ledger before review with a PENDING gate")
                ledger.update(beads=binding, formal_context=str(args.context.resolve()), registered_revision=None)
                if args.flow and args.flow != args.context.resolve() / "FLOW.json":
                    raise ValueError("formal projection must use the canonical draft FLOW.json")
                ledger["dashboard_path"] = str(args.context.resolve() / "FLOW.json")
            ledger.setdefault("history", [])
            if args.history:
                ledger["legacy_history_ref"] = str(args.history)
            validate(ledger)
            changed = True
        else:
            ledger = read(path)
            validate(ledger)
            binding = formal_boundary(args, ledger)
            if instant(ledger["updated_at"]) > instant(timestamp):
                raise ValueError("ledger updated_at is ahead of the host clock")
            if binding:
                try:
                    formal_run(args, ledger, path, timestamp)
                    if args.command != "prepare-registration":
                        statuses = verified_statuses(ledger)
                        project(ledger, path, statuses)
                except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                    project(ledger, path, stale=True)
                    raise ValueError(f"formal operation blocked; snapshot retained: {error}") from error
                print(f"OK {args.command}")
                return
            if args.command in ("prepare-registration", "register"):
                raise ValueError("registration requires formal --context")
            changed = args.command != "sync" and transition(ledger, args, timestamp)
        if changed:
            ledger["updated_at"] = timestamp
            event = {"at": timestamp, "action": args.command}
            for field in ("unit", "evidence", "field", "at"):
                if hasattr(args, field):
                    event["recovered_at" if field == "at" else field] = getattr(args, field)
            ledger["history"].append(event)
            validate(ledger)
            write(path, ledger)
        try:
            if binding:
                project(ledger, path, stale=True)
            else:
                project(ledger, path)
        except (OSError, ValueError) as error:
            raise ValueError(f"ledger saved; dashboard sync failed: {error}; rerun sync") from error
        print(f"OK {args.command}" + (" (unchanged)" if not changed else ""))


def main():
    try:
        run(parser().parse_args())
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
