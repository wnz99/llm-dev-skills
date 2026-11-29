"""Exercise installed ledger CLI through real files and subprocesses."""

from datetime import datetime, timezone
import importlib.util
import copy
import os
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "skills/wnz-phase-executor/scripts/ledger.py"


class TaskLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        # An installed package must not depend on its repository or sibling skills.
        self.script = self.root / "ledger.py"
        shutil.copyfile(SCRIPT, self.script)
        self.ledger = self.root / "ledger.json"
        self.seed = self.root / "seed.json"
        self.metadata = {"authority": {"requirements_ref": "requirements.md"},
                         "gate": {"status": "PENDING"}, "dispatches": [], "tasks": []}
        self.seed.write_text(json.dumps(self.metadata))

    def cli(self, *arguments, success=True):
        result = subprocess.run([sys.executable, str(self.script), "--ledger", str(self.ledger),
                                 *map(str, arguments)], capture_output=True, text=True)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def load(self):
        return json.loads(self.ledger.read_text())

    def init_task(self, *options):
        self.cli("init", "--seed", self.seed, *options)
        self.cli("add", "task-2", "--title", "Extract shared primitives", "--dashboard-id", "2")

    def test_clock_lifecycle_retries_and_reopening_preserve_first_start(self):
        self.init_task()
        before = datetime.now(timezone.utc)
        self.cli("start", "task-2")
        started = self.load()["tasks"][0]["started_at"]
        self.assertGreaterEqual(datetime.fromisoformat(started.replace("Z", "+00:00")), before)
        self.cli("start", "task-2")
        self.assertEqual(self.load()["tasks"][0]["started_at"], started)
        self.cli("complete", "task-2", "--evidence", "reports/review.md")
        completed = self.ledger.read_bytes()
        self.cli("complete", "task-2", "--evidence", "reports/review.md")
        self.assertEqual(self.ledger.read_bytes(), completed)
        self.cli("start", "task-2", success=False)
        self.cli("reopen", "task-2", "--evidence", "new requirement")
        task = self.load()["tasks"][0]
        self.assertEqual(task["started_at"], started)
        self.assertIsNone(task["completed_at"])
        self.assertIsNone(task["accepted_state_ref"])
        self.assertEqual(task["status"], "in_progress")
        self.assertEqual(self.load()["gate"], {"status": "PENDING"})

    def test_invalid_transitions_and_input_never_change_ledger(self):
        self.init_task()
        original = self.ledger.read_bytes()
        cases = [("complete", "task-2", "--evidence", "review"),
                 ("reopen", "task-2", "--evidence", "change"),
                 ("start", "unknown"),
                 ("add", "other", "--title", "Other", "--dashboard-id", "2"),
                 ("add", "empty", "--title", " "),
                 ("recover-time", "task-2", "--field", "started_at", "--at",
                  "2026-01-01T00:00:00Z", "--evidence", "log")]
        for arguments in cases:
            with self.subTest(arguments=arguments):
                self.cli(*arguments, success=False)
                self.assertEqual(self.ledger.read_bytes(), original)

    def test_projection_and_retry_after_missing_dashboard(self):
        flow = self.root / "FLOW.json"
        result = self.cli("init", "--seed", self.seed, "--flow", flow, success=False)
        self.assertIn("ledger saved; dashboard sync failed", result.stderr)
        self.assertTrue(self.ledger.exists())
        # Restore projection target; sync may not reset task metadata or gates.
        flow.write_text(json.dumps({"schema": 1, "tasks": {}, "updated_at": "2020-01-01T00:00:00Z",
                                    "steps": {"9": {"state": "active"}}, "next": "wave gate"}))
        self.cli("add", "task-2", "--title", "x" * 210, "--dashboard-id", "2")
        self.cli("start", "task-2")
        canonical = self.ledger.read_bytes()
        self.cli("sync")
        self.assertEqual(self.ledger.read_bytes(), canonical)
        projected = json.loads(flow.read_text())
        task = projected["tasks"]["2"]
        self.assertEqual(task["status"], "in_progress")
        self.assertEqual(task["started_at"], self.load()["tasks"][0]["started_at"])
        self.assertNotIn("completed_at", task)
        self.assertEqual(task["summary"], "x" * 199 + "…")
        self.assertEqual(projected["steps"], {"9": {"state": "active"}})
        self.assertEqual(projected["next"], "wave gate")
        self.cli("check")
        projected["tasks"]["2"]["status"] = "done"
        flow.write_text(json.dumps(projected))
        before = flow.read_bytes()
        self.cli("check", success=False)
        self.assertEqual(flow.read_bytes(), before)
        self.cli("sync")
        self.cli("check")
        self.cli("add", "unicode", "--title", "😀" * 110)
        unicode_summary = json.loads(flow.read_text())["tasks"]["unicode"]["summary"]
        self.assertEqual(unicode_summary, "😀" * 99 + "…")

    def test_recovery_requires_missing_time_and_preserves_evidence(self):
        self.metadata["tasks"] = [{"unit_id": "task-2", "title": "Legacy", "status": "done",
                                   "started_at": None, "completed_at": "2020-01-01T00:05:00Z"}]
        self.seed.write_text(json.dumps(self.metadata))
        legacy = self.root / "old-ledger.md"
        legacy.write_text("original history, including estimates\n")
        self.cli("init", "--seed", self.seed, "--history", legacy)
        self.cli("recover-time", "task-2", "--field", "started_at", "--at",
                 "2020-01-01T00:00:00Z", "--evidence", "session.jsonl:42")
        ledger = self.load()
        self.assertEqual(ledger["tasks"][0]["started_at"], "2020-01-01T00:00:00Z")
        self.assertEqual(ledger["history"][-1]["evidence"], "session.jsonl:42")
        self.assertEqual(legacy.read_text(), "original history, including estimates\n")
        self.cli("recover-time", "task-2", "--field", "started_at", "--at",
                 "2020-01-01T00:01:00Z", "--evidence", "estimate", success=False)
        self.cli("init", "--seed", self.seed, success=False)

    def test_concurrent_writers_keep_all_tasks(self):
        self.cli("init", "--seed", self.seed)
        writers = [subprocess.Popen([sys.executable, str(self.script), "--ledger", str(self.ledger),
                                     "add", str(i), "--title", f"Task {i}"],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                   for i in range(8)]
        for writer in writers:
            _, error = writer.communicate(timeout=10)
            self.assertEqual(writer.returncode, 0, error)
        self.assertEqual({task["unit_id"] for task in self.load()["tasks"]}, {str(i) for i in range(8)})

    def test_duplicate_keys_symlinks_and_bad_timestamps_rejected(self):
        self.seed.write_text('{"tasks": [], "tasks": []}')
        self.cli("init", "--seed", self.seed, success=False)
        self.assertFalse(self.ledger.exists())
        self.seed.write_text(json.dumps(self.metadata))
        self.init_task()
        self.cli("recover-time", "task-2", "--field", "started_at", "--at",
                 "2020-01-01T00:00:00", "--evidence", "log", success=False)
        real = self.root / "real.json"
        self.ledger.rename(real)
        self.ledger.symlink_to(real)
        self.cli("start", "task-2", success=False)

    def test_failed_atomic_replace_retains_original_and_cleans_temporary(self):
        specification = importlib.util.spec_from_file_location("task_ledger", self.script)
        module = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(module)
        self.init_task()
        before = self.ledger.read_bytes()
        with patch.object(module.os, "replace", side_effect=OSError("disk failure")):
            with self.assertRaises(OSError):
                module.write(self.ledger, {"broken": True})
        self.assertEqual(self.ledger.read_bytes(), before)
        self.assertEqual(list(self.root.glob(".ledger.json.*")), [])


class FormalTaskLedgerTests(unittest.TestCase):
    """Fault injection uses the deployed CLI event shape proven in the preflight."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        specification = importlib.util.spec_from_file_location("formal_ledger", SCRIPT)
        self.module = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(self.module)
        self.draft = self.root / "project/.planning/drafts/flow"
        self.draft.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(self.root / "project")], check=True)
        (self.draft / "PLAN.md").write_text("# Approved plan\nT1: t1-task\n")
        self.ledger = self.root / "ledger.json"
        self.flow = self.draft / "FLOW.json"
        self.flow.write_text(json.dumps({"schema": 1, "tasks": {}, "next": "Review the result",
                                        "updated_at": "2020-01-01T00:00:00Z", "steps": {"9": {"state": "active"}}}))
        self.binding = {"mode": "beads", "flow_id": "flow", "prefix": "t1",
                        "checkout": str(self.root / "project"), "workspace": str(self.root / "beads"),
                        "ledger_path": str(self.ledger)}
        (self.draft / "DISCOVERY.md").write_text("# Discovery\n```json\n" + json.dumps({"execution": self.binding}) + "\n```\n")
        self.task = {"unit_id": "T1", "beads_id": "t1-task", "title": "Exact heading",
                     "description": "Deliverable, ownership and constraints", "acceptance": "Observable proof",
                     "dependencies": [], "started_at": None, "completed_at": None, "accepted_state_ref": None}
        self.seed = self.root / "seed.json"
        self.seed.write_text(json.dumps({"gate": {"status": "PENDING"}, "semantic_revision": "r1", "tasks": [self.task]}))
        self.issue = {"id": "t1-task", "status": "open", "title": self.task["title"],
                      "description": self.task["description"], "acceptance_criteria": self.task["acceptance"],
                      "metadata": {"executor_identity": {"flow_id": "flow", "unit_id": "T1"}}, "dependencies": []}
        self.events = []
        self.issues = {self.issue["id"]: self.issue}
        self.issue_events = {self.issue["id"]: self.events}
        self.writes = 0
        self.real_beads_call = self.module.beads_call
        self.fake = patch.object(self.module, "beads_call", side_effect=self.beads)
        self.fake.start()
        self.addCleanup(self.fake.stop)
        self.run_cli("init", "--seed", self.seed, "--flow", self.flow)

    def beads(self, binding, command, *arguments, actor=None, readonly=True):
        self.assertEqual(binding, self.binding)
        issue = self.issues[arguments[0]]
        if command == "show":
            return [copy.deepcopy(issue)]
        if command == "history":
            return copy.deepcopy(self.issue_events[issue["id"]])
        self.assertEqual(command, "update")
        self.assertFalse(readonly)
        expected = arguments[arguments.index("--if-status") + 1]
        target = arguments[arguments.index("--status") + 1]
        if issue["status"] != expected:
            raise ValueError("guard mismatch")
        self.external(target, actor, issue["id"])
        self.writes += 1
        return [copy.deepcopy(issue)]

    def external(self, target, actor="external", issue_id="t1-task"):
        issue = self.issues[issue_id]
        events = self.issue_events[issue_id]
        old = copy.deepcopy(issue)
        issue["status"] = target
        events.append({"id": f"event-{len(events)}", "issue_id": issue_id,
                            "event_type": "closed" if target == "closed" else "status_changed",
                            "actor": actor, "old_value": json.dumps(old),
                            "new_value": json.dumps({"status": target}), "created_at": "2026-01-01T00:00:00Z"})

    def run_cli(self, *arguments, context=True):
        if arguments[0] == "start" and "--evidence" not in arguments:
            arguments = (*arguments, "--evidence", "dispatch.md")
        options = ["--ledger", str(self.ledger)]
        if context:
            options += ["--context", str(self.draft)]
        args = self.module.parser().parse_args([*options, *map(str, arguments)])
        self.module.run(args)

    def load(self):
        return json.loads(self.ledger.read_text())

    def approve(self):
        ledger = self.load()
        ledger["gate"] = {"status": "APPROVED", "cycle_id": "c1", "round": 1,
                          "plan_review": {"verdict": "APPROVED", "semantic_revision": "r1", "cycle_id": "c1", "round": 1}}
        ledger["execution_authorization"] = "User approved r1 sequential implementation"
        self.module.write(self.ledger, ledger)

    def register(self):
        self.approve()
        self.run_cli("prepare-registration", "--evidence", "approval.md")
        self.run_cli("register", "--evidence", "registration.md")

    def test_pre_registration_recovers_gate_and_blocks_dispatch_without_beads(self):
        ledger = self.load()
        self.assertEqual(ledger["ledger_schema"], 2)
        self.assertEqual(ledger["gate"]["status"], "PENDING")
        self.assertNotIn("status", ledger["tasks"][0])
        self.module.beads_call.assert_not_called()
        before = self.ledger.read_bytes()
        with self.assertRaisesRegex(ValueError, "not fully registered"):
            self.run_cli("start", "T1")
        self.assertEqual(self.ledger.read_bytes(), before)
        self.run_cli("check", context=False)
        self.module.beads_call.assert_not_called()
        self.register()
        self.assertEqual(self.load()["gate"]["cycle_id"], "c1")
        self.assertEqual([event["action"] for event in self.load()["history"]], ["init", "prepare-registration", "register"])

    def test_lifecycle_retries_preserve_evidence_times_and_unrelated_flow_fields(self):
        self.register()
        self.run_cli("start", "T1")
        started = self.load()["tasks"][0]["started_at"]
        self.run_cli("start", "T1")
        self.run_cli("complete", "T1", "--evidence", "accepted.md")
        completed = self.ledger.read_bytes()
        self.run_cli("complete", "T1", "--evidence", "accepted.md")
        self.assertEqual(self.ledger.read_bytes(), completed)
        self.assertEqual(self.writes, 2)
        self.assertEqual(json.loads(self.flow.read_text())["tasks"]["T1"]["status"], "done")
        self.run_cli("reopen", "T1", "--evidence", "invalidation.md")
        task = self.load()["tasks"][0]
        self.assertEqual(task["started_at"], started)
        self.assertIsNone(task["completed_at"])
        self.assertIsNone(task["accepted_state_ref"])
        self.assertNotIn("accepted_close", task)
        self.run_cli("complete", "T1", "--evidence", "accepted-again.md")
        self.run_cli("sync")
        flow = json.loads(self.flow.read_text())
        self.assertEqual(flow["steps"], {"9": {"state": "active"}})
        self.assertEqual(flow["next"], "Review the result")

    def test_external_reopen_and_reclose_blocks_with_identical_final_status(self):
        self.register()
        self.run_cli("start", "T1")
        self.run_cli("complete", "T1", "--evidence", "accepted.md")
        last_good = json.loads(self.flow.read_text())["tasks"]
        before = self.ledger.read_bytes()
        self.external("in_progress")
        self.external("closed")
        for command in (("sync",), ("complete", "T1", "--evidence", "accepted.md")):
            with self.assertRaisesRegex(ValueError, "accepted transition"):
                self.run_cli(*command)
        flow = json.loads(self.flow.read_text())
        self.assertEqual(flow["tasks"], last_good)
        self.assertEqual(flow["next"].splitlines()[0], self.module.STALE)
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_failed_read_and_external_close_never_create_acceptance(self):
        self.register()
        self.run_cli("start", "T1")
        self.external("closed")
        before = self.ledger.read_bytes()
        with self.assertRaisesRegex(ValueError, "accepted transition"):
            self.run_cli("complete", "T1", "--evidence", "accepted.md")
        self.assertEqual(self.ledger.read_bytes(), before)
        with patch.object(self.module, "beads_call", side_effect=ValueError("offline")):
            with self.assertRaisesRegex(ValueError, "offline"):
                self.run_cli("sync")
        self.assertIsNone(self.load()["tasks"][0]["accepted_state_ref"])

    def test_pending_write_before_and_after_interrupt_has_one_history_event(self):
        self.register()
        # Persisted intent, process interrupted before a Beads write.
        with patch.object(self.module, "resolve_operation", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.run_cli("start", "T1")
        operation = self.load()["pending_operation"]
        self.assertEqual(self.writes, 0)
        with self.assertRaisesRegex(ValueError, "has not written"):
            self.run_cli("sync")
        self.run_cli("start", "T1")
        self.assertEqual(self.load()["tasks"][0]["started_at"], operation["at"])
        self.assertEqual(self.writes, 1)
        write = self.module.write
        def interrupt_after_external(path, value):
            if path == self.ledger and not value.get("pending_operation") and value["history"][-1]["action"] == "complete":
                raise KeyboardInterrupt
            return write(path, value)
        with patch.object(self.module, "write", side_effect=interrupt_after_external):
            with self.assertRaises(KeyboardInterrupt):
                self.run_cli("complete", "T1", "--evidence", "accepted.md")
        self.assertEqual(self.issue["status"], "closed")
        self.assertIn("pending_operation", self.load())
        self.run_cli("sync")
        self.run_cli("sync")
        ledger = self.load()
        self.assertNotIn("pending_operation", ledger)
        self.assertEqual(self.writes, 2)
        self.assertEqual(len([event for event in ledger["history"] if event["action"] == "complete"]), 1)
        self.assertEqual(ledger["tasks"][0]["accepted_state_ref"], "accepted.md")

    def test_pending_target_reached_by_external_writer_blocks_finalization(self):
        self.register()
        with patch.object(self.module, "resolve_operation", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.run_cli("start", "T1")
        self.external("in_progress")
        before = self.ledger.read_bytes()
        for command in (("sync",), ("start", "T1")):
            with self.assertRaisesRegex(ValueError, "conflicts"):
                self.run_cli(*command)
        self.assertEqual(self.ledger.read_bytes(), before)
        self.assertEqual(self.writes, 0)

    def test_unwritten_start_retry_revalidates_prerequisite_before_mutation(self):
        ledger = self.load()
        dependent = copy.deepcopy(self.task)
        dependent.update(unit_id="T2", beads_id="t1-dependent", dependencies=["T1"])
        ledger["tasks"].append(dependent)
        self.module.write(self.ledger, ledger)
        issue = copy.deepcopy(self.issue)
        issue.update(id="t1-dependent", metadata={"executor_identity": {"flow_id": "flow", "unit_id": "T2"}},
                     dependencies=[{"id": "t1-task", "dependency_type": "blocks"}])
        self.issues[issue["id"]] = issue
        self.issue_events[issue["id"]] = []
        self.register()
        self.run_cli("start", "T1")
        self.run_cli("complete", "T1", "--evidence", "accepted.md")
        with patch.object(self.module, "resolve_operation", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.run_cli("start", "T2")
        before = self.ledger.read_bytes()
        last_good = json.loads(self.flow.read_text())["tasks"]
        writes = self.writes
        self.external("in_progress")
        self.external("closed")
        with self.assertRaisesRegex(ValueError, "accepted transition"):
            self.run_cli("start", "T2")
        self.assertEqual(self.writes, writes)
        self.assertEqual(issue["status"], "open")
        self.assertEqual(self.ledger.read_bytes(), before)
        self.assertEqual(self.load()["pending_operation"]["unit"], "T2")
        flow = json.loads(self.flow.read_text())
        self.assertEqual(flow["tasks"], last_good)
        self.assertEqual(flow["next"].splitlines()[0], self.module.STALE)

        # Even consistent invalidation evidence cannot make an unfinished
        # prerequisite eligible for dispatch of the retained dependent intent.
        ledger = self.load()
        prerequisite = ledger["tasks"][0]
        prerequisite.update(completed_at=None, accepted_state_ref=None)
        prerequisite.pop("accepted_close")
        self.module.write(self.ledger, ledger)
        self.external("in_progress")
        before = self.ledger.read_bytes()
        with self.assertRaisesRegex(ValueError, "dependencies do not have accepted completion"):
            self.run_cli("start", "T2")
        self.assertEqual(self.writes, writes)
        self.assertEqual(issue["status"], "open")
        self.assertEqual(self.ledger.read_bytes(), before)
        self.assertEqual(json.loads(self.flow.read_text())["tasks"], last_good)

    def test_approved_amendment_replaces_interrupted_registration_in_same_ledger(self):
        self.approve()
        self.run_cli("prepare-registration", "--evidence", "approval.md")
        ledger = self.load()
        previous_history = copy.deepcopy(ledger["history"])
        ledger["semantic_revision"] = "r2"
        self.module.write(self.ledger, ledger)
        before = self.ledger.read_bytes()
        with self.assertRaisesRegex(ValueError, "plan review tuple"):
            self.run_cli("prepare-registration", "--evidence", "amendment-approved.md")
        self.assertEqual(self.ledger.read_bytes(), before)
        ledger["gate"]["plan_review"]["semantic_revision"] = "r2"
        ledger["execution_authorization"] = "User approved r2 sequential implementation"
        self.module.write(self.ledger, ledger)
        self.run_cli("prepare-registration", "--evidence", "amendment-approved.md")
        self.assertEqual(self.load()["registration_pending"], "r2")
        prepared = self.ledger.read_bytes()
        self.run_cli("prepare-registration", "--evidence", "amendment-approved.md")
        self.assertEqual(self.ledger.read_bytes(), prepared)
        ledger = self.load()
        ledger["tasks"][0]["title"] = "Amended heading"
        self.module.write(self.ledger, ledger)
        self.issue["title"] = "Amended heading"
        self.run_cli("register", "--evidence", "amendment-readback.md")
        registered = self.load()
        self.assertEqual(registered["registered_revision"], "r2")
        self.assertEqual(registered["registered_graph"][0]["title"], "Amended heading")
        self.assertNotIn("registration_pending", registered)
        self.assertEqual(registered["history"][:len(previous_history)], previous_history)
        self.assertEqual(registered["gate"], ledger["gate"])
        self.assertEqual([event["action"] for event in registered["history"]],
                         ["init", "prepare-registration", "prepare-registration", "register"])

    def test_failed_guard_readback_and_stale_notice_write_order(self):
        self.register()
        original = self.beads
        def lose_response(binding, command, *arguments, **options):
            value = original(binding, command, *arguments, **options)
            if command == "update":
                raise ValueError("lost CLI response after commit")
            return value
        with patch.object(self.module, "beads_call", side_effect=lose_response):
            self.run_cli("start", "T1")
        self.assertEqual(self.writes, 1)
        with patch.object(self.module, "beads_call", side_effect=lambda binding, command, *arguments, **options:
                          (_ for _ in ()).throw(ValueError("guard mismatch")) if command == "update"
                          else original(binding, command, *arguments, **options)):
            with self.assertRaisesRegex(ValueError, "has not written"):
                self.run_cli("complete", "T1", "--evidence", "accepted.md")
        self.assertIn("pending_operation", self.load())
        self.run_cli("complete", "T1", "--evidence", "accepted.md")
        before = self.ledger.read_bytes()
        with patch.object(self.module, "project", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.run_cli("reopen", "T1", "--evidence", "invalidation.md")
        self.assertEqual(self.writes, 2)
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_formal_standalone_bypass_and_mismatched_binding_leave_bytes_unchanged(self):
        before = self.ledger.read_bytes()
        with self.assertRaisesRegex(ValueError, "requires --context"):
            self.run_cli("start", "T1", context=False)
        discovery = self.draft / "DISCOVERY.md"
        discovery.write_text(discovery.read_text().replace('"prefix": "t1"', '"prefix": "other"'))
        with self.assertRaisesRegex(ValueError, "binding differs"):
            self.run_cli("sync")
        self.assertEqual(self.ledger.read_bytes(), before)
        # A legacy formal record cannot become writable by omitting context.
        ledger = self.load()
        for key in ("beads", "formal_context"):
            del ledger[key]
        ledger["ledger_schema"] = 1
        ledger["tasks"][0]["status"] = "pending"
        self.module.write(self.ledger, ledger)
        before = self.ledger.read_bytes()
        with self.assertRaisesRegex(ValueError, "requires --context"):
            self.run_cli("start", "T1", context=False)
        with self.assertRaisesRegex(ValueError, "legacy formal"):
            self.run_cli("start", "T1")
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_registration_retry_and_retirement_preserve_gate_and_prior_evidence(self):
        self.register()
        registered = self.ledger.read_bytes()
        self.run_cli("register", "--evidence", "registration.md")
        self.assertEqual(self.ledger.read_bytes(), registered)
        self.run_cli("start", "T1")
        self.run_cli("complete", "T1", "--evidence", "accepted.md")
        ledger = self.load()
        previous_history = copy.deepcopy(ledger["history"])
        ledger["semantic_revision"] = "r2"
        ledger["gate"]["plan_review"]["semantic_revision"] = "r2"
        self.module.write(self.ledger, ledger)
        self.run_cli("prepare-registration", "--evidence", "amendment-approved.md")
        ledger = self.load()
        ledger["tasks"][0]["retired"] = True
        self.module.write(self.ledger, ledger)
        self.run_cli("register", "--evidence", "retirement-readback.md")
        self.assertEqual(self.load()["history"][:len(previous_history)], previous_history)
        self.assertEqual(self.load()["tasks"][0]["accepted_state_ref"], "accepted.md")
        self.assertEqual(json.loads(self.flow.read_text())["tasks"], {})
        with self.assertRaisesRegex(ValueError, "retired"):
            self.run_cli("start", "T1")

    def test_registration_drift_blocks_and_recovery_removes_only_reserved_notice(self):
        self.approve()
        self.run_cli("prepare-registration", "--evidence", "approval.md")
        self.issue["acceptance_criteria"] = "Different criteria"
        with self.assertRaisesRegex(ValueError, "acceptance differs"):
            self.run_cli("register", "--evidence", "readback.md")
        self.assertIn("registration_pending", self.load())
        self.issue["acceptance_criteria"] = self.task["acceptance"]
        self.run_cli("register", "--evidence", "readback.md")
        self.issue["dependencies"] = [{"id": "t1-unapproved", "dependency_type": "blocks"}]
        before = self.ledger.read_bytes()
        with self.assertRaisesRegex(ValueError, "dependency graph differs"):
            self.run_cli("start", "T1")
        self.assertEqual(self.ledger.read_bytes(), before)
        flow = json.loads(self.flow.read_text())
        flow["next"] += "\nUnrelated coordinator notice"
        self.flow.write_text(json.dumps(flow))
        self.issue["dependencies"] = []
        self.run_cli("sync")
        self.assertEqual(json.loads(self.flow.read_text())["next"], "Review the result\nUnrelated coordinator notice")

    def test_new_formal_schema_one_initialization_cannot_use_projection_as_bypass(self):
        self.ledger.unlink()
        seed = {"tasks": [], "gate": {"status": "PENDING"}}
        self.seed.write_text(json.dumps(seed))
        with self.assertRaisesRegex(ValueError, "requires --context"):
            self.run_cli("init", "--seed", self.seed, "--flow", self.flow, context=False)
        self.assertFalse(self.ledger.exists())
        self.run_cli("init", "--seed", self.seed)
        self.assertEqual(self.load()["dashboard_path"], str(self.flow))

    def test_recover_time_rejects_pending_and_open_completion_times(self):
        self.register()
        for field in ("started_at", "completed_at"):
            with self.assertRaisesRegex(ValueError, "conflicts with current Beads status"):
                self.run_cli("recover-time", "T1", "--field", field, "--at", "2020-01-01T00:00:00Z", "--evidence", "timestamped.md")
        self.run_cli("start", "T1")
        before = self.ledger.read_bytes()
        with self.assertRaisesRegex(ValueError, "conflicts with current Beads status"):
            self.run_cli("recover-time", "T1", "--field", "completed_at", "--at", "2020-01-01T00:00:00Z", "--evidence", "timestamped.md")
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_shared_workspace_preflight_and_writes_require_effective_isolation(self):
        storage = Path(self.binding["workspace"]) / ".beads"
        storage.mkdir(parents=True)
        (storage / "metadata.json").write_text(json.dumps({"dolt_mode": "embedded", "backend": "dolt", "dolt_database": "t1"}))
        config = storage / "config.yaml"
        settings = "backup:\n  enabled: true\nexport:\n  auto: true\nsync:\n  remote: team\n"
        config.write_text(settings)
        effective = {"backup.enabled": False, "export.auto": "false", "dolt.local-only": True}
        mutations = []

        def cli(command, **options):
            environment = options["env"]
            self.assertEqual(environment["BEADS_DIR"], str(storage))
            self.assertNotIn("BEADS_DOLT_SERVER_HOST", environment)
            self.assertNotIn("TMPDIR", environment)
            self.assertEqual(environment["BD_DISABLE_METRICS"], "1")
            self.assertEqual(environment["BD_BACKUP_ENABLED"], "false")
            self.assertEqual(environment["BD_EXPORT_AUTO"], "false")
            self.assertEqual(environment["BD_DOLT_LOCAL_ONLY"], "true")
            self.assertIn("--sandbox", command)
            if command[-1] == "context":
                self.assertIn("--readonly", command)
                value = {"is_redirected": False, "dolt_mode": "embedded", "beads_dir": str(storage),
                         "repo_root": self.binding["workspace"], "database": "t1"}
            elif "config" in command:
                self.assertIn("--readonly", command)
                value = {"effective": effective[command[-1]]}
            else:
                self.assertNotIn("--readonly", command)
                mutations.append(command)
                value = [{}]
            return subprocess.CompletedProcess(command, 0, json.dumps(value), "")

        preflight = self.module.parser().parse_args(["preflight", self.binding["workspace"]])
        with patch.dict(os.environ, {"BEADS_DIR": "/global/redirect", "BEADS_DOLT_SERVER_HOST": "remote.invalid",
                                     "BD_BACKUP_ENABLED": "true", "BD_DOLT_LOCAL_ONLY": "false"}):
            with patch.object(self.module.subprocess, "run", side_effect=cli):
                before = self.ledger.read_bytes(), self.flow.read_bytes()
                self.module.run(preflight)
                self.assertEqual(mutations, [])
                self.assertEqual((self.ledger.read_bytes(), self.flow.read_bytes()), before)
                self.real_beads_call(self.binding, "update", "t1-task", "--if-status", "open", "--status", "in_progress", actor="operation", readonly=False)
                for key, unsafe in (("backup.enabled", True), ("export.auto", None), ("dolt.local-only", False)):
                    with self.subTest(key=key), patch.dict(effective, {key: unsafe}):
                        with self.assertRaisesRegex(ValueError, key):
                            self.module.run(preflight)
                        with self.assertRaisesRegex(ValueError, key):
                            self.real_beads_call(self.binding, "update", "t1-task", "--if-status", "open", "--status", "in_progress", actor="other", readonly=False)
        self.assertEqual(len(mutations), 1)
        self.assertEqual(config.read_text(), settings)


if __name__ == "__main__":
    unittest.main()
