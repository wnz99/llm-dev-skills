"""Disposable real Git operations; controlled read-only GitHub evidence only."""

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import merged_pr_cleanup as core
CWD_USERS = core.cwd_users


class Provider(core.Commands):
    def __init__(self, fixture):
        super().__init__(seconds=60)
        self.fixture = fixture
        self.calls = []
        self.change = None

    def api(self, endpoint, graphql=False):
        self.calls.append(endpoint)
        f = self.fixture
        if self.change:
            value = self.change(endpoint)
            if value is not None:
                return value
        if graphql:
            return {"data": {"repository": {"branchProtectionRules": {
                "nodes": [], "pageInfo": {"hasNextPage": False}}}}}
        if "/rules/branches/" in endpoint:
            return []
        if "/git/ref/heads/" in endpoint:
            return {"ref": "refs/heads/" + f.base, "object": {"type": "commit", "sha": f.base_tip}}
        if "/compare/" in endpoint:
            ancestor = f.git("merge-base", "--is-ancestor", f.merge_oid, f.base_tip, check=False).returncode == 0
            status = "identical" if f.merge_oid == f.base_tip else "ahead" if ancestor else "diverged"
            return {"status": status, "base_commit": {"sha": f.merge_oid},
                    "merge_base_commit": {"sha": f.merge_oid}}
        if "/pulls?" in endpoint:
            query = parse_qs(urlsplit(endpoint).query)
            return [] if "base" in query else copy.deepcopy(f.rows)
        if endpoint.endswith("/pulls/7"):
            return copy.deepcopy(f.pr)
        if endpoint.startswith("repos/"):
            name = endpoint[len("repos/"):]
            if name == "owner/widget":
                return {"id": 11, "full_name": name, "fork": False, "default_branch": "main"}
            if name == "contributor/widget":
                return {"id": 22, "full_name": name, "fork": True, "default_branch": "main",
                        "parent": {"id": 11, "full_name": "owner/widget"}}
        raise AssertionError("Unexpected provider request: " + endpoint)


class MergedCleanupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="merged-pr-check-")
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name).resolve()
        self.repo = self.home / "permanent checkout"
        self.repo.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.test")
        (self.repo / "tracked").write_text("initial\n")
        (self.repo / ".gitignore").write_text("ignored/\n")
        self.git("add", ".")
        self.git("commit", "-m", "initial")
        self.git("remote", "add", "source", "git@github.com:owner/widget.git")
        self.state = self.home / "private state"
        self.base = "main"
        self.name = "feature/delivered"
        self.ref = "refs/heads/" + self.name
        self.tree = self.home / "linked checkout"
        self.git("worktree", "add", "-b", self.name, str(self.tree))
        (self.tree / "tracked").write_text("delivered\n")
        self.git("commit", "-am", "feature delivered", repo=self.tree)
        self.tip = self.git("rev-parse", self.ref).stdout.strip()
        self.git("merge", "--squash", self.ref)
        self.git("commit", "-m", "squash result")
        self.base_tip = self.git("rev-parse", "HEAD").stdout.strip()
        self.merge_oid = self.base_tip
        self.set_pr()
        self.commands = Provider(self)
        self.cwd_patch = patch.object(core, "cwd_users", return_value=[])
        self.cwd_patch.start()
        self.addCleanup(self.cwd_patch.stop)
        self.claim()
        self.release()

    def git(self, *args, repo=None, check=True):
        return subprocess.run(["git", "-C", str(repo or self.repo), *args],
                              capture_output=True, text=True, check=check)

    def set_pr(self, fork=False):
        head = {"id": 22 if fork else 11, "full_name": "contributor/widget" if fork else "owner/widget"}
        self.pr = {"number": 7, "head": {"ref": self.name, "sha": self.tip, "repo": head},
                   "base": {"ref": self.base, "repo": {"id": 11, "full_name": "owner/widget"}},
                   "merged": True, "state": "closed", "merged_at": "2027-01-01T10:00:00Z",
                   "merge_commit_sha": self.merge_oid}
        self.rows = [copy.deepcopy(self.pr)]

    def claim(self, commands=None):
        return core.transition(self.tree, self.ref, "claim", os.getpid(),
                               commands=commands or self.commands, state_directory=self.state)

    def release(self):
        return core.transition(self.repo, self.ref, "release", os.getpid(),
                               commands=self.commands, state_directory=self.state)

    def run_cleanup(self, mutate=True, repo=None):
        return core.run_cleanup(repo or self.repo, mutate, commands=self.commands, state_directory=self.state)

    def first(self, mutate=True, repo=None):
        result = self.run_cleanup(mutate, repo)
        self.assertTrue(result["candidates"], result)
        return result["candidates"][0]

    def preserved(self, guard=None):
        result = self.first()
        self.assertEqual(result["status"], "deferred", result)
        if guard:
            self.assertEqual(result["guard"], guard, result)
        self.assertTrue(self.tree.exists())
        self.assertEqual(self.git("rev-parse", self.ref).stdout.strip(), self.tip)
        return result

    def test_squash_exact_historical_head_removed_and_reentry_quiet(self):
        self.assertNotEqual(self.tip, self.merge_oid)
        result = self.first()
        self.assertEqual(result["status"], "removed", result)
        self.assertFalse(self.tree.exists())
        self.assertNotIn(self.ref, self.git("for-each-ref", "--format=%(refname)").stdout)
        self.assertEqual(self.run_cleanup()["status"], "quiet")
        self.assertEqual(self.git("rev-parse", "main").stdout.strip(), self.base_tip)

    def test_inspect_keeps_eligible_tree(self):
        self.assertEqual(self.first(False)["status"], "eligible")
        self.assertTrue(self.tree.exists())

    def test_allowed_prefixes_bases_and_never_enrolled_repositories(self):
        for prefix, base in (("fix", "develop"), ("docs", "staging"), ("chore", "main")):
            with self.subTest(prefix=prefix):
                if self.tree.exists():
                    self.git("worktree", "remove", str(self.tree))
                self.git("branch", "-m", self.name, prefix + "/delivered")
                self.name = prefix + "/delivered"
                self.ref = "refs/heads/" + self.name
                self.git("worktree", "add", str(self.tree), self.name)
                self.base = base
                self.set_pr()
                self.claim()
                self.release()
                self.assertEqual(self.first()["status"], "removed")
                # Set up a fresh ordinary topic in this never-enrolled repository.
                self.name = "feature/new"
                self.ref = "refs/heads/" + self.name
                self.git("branch", self.name, self.tip)

    def test_regular_merge_result_is_proved(self):
        self.git("reset", "--hard", self.tip + "^")
        self.git("merge", "--no-ff", self.ref, "-m", "regular merge result")
        self.base_tip = self.git("rev-parse", "HEAD").stdout.strip()
        self.merge_oid = self.base_tip
        self.set_pr()
        self.assertEqual(self.first()["status"], "removed")
        self.assertTrue(any("/compare/" + self.merge_oid in call for call in self.commands.calls))

    def test_rebase_result_is_proved_without_original_head_ancestry(self):
        old_base = self.git("rev-parse", self.tip + "^").stdout.strip()
        self.git("reset", "--hard", old_base)
        (self.repo / "base-advance").write_text("base work")
        self.git("add", ".")
        self.git("commit", "-m", "base advanced")
        replay = self.home / "server replay"
        self.git("worktree", "add", "--detach", str(replay), self.tip)
        self.git("rebase", "--onto", "main", old_base, repo=replay)
        self.merge_oid = self.git("rev-parse", "HEAD", repo=replay).stdout.strip()
        self.git("merge", "--ff-only", self.merge_oid)
        self.git("worktree", "remove", str(replay))
        self.base_tip = self.merge_oid
        self.set_pr()
        self.assertNotEqual(self.merge_oid, self.tip)
        self.assertEqual(self.git("merge-base", "--is-ancestor", self.tip, self.base_tip, check=False).returncode, 1)
        self.assertEqual(self.first()["status"], "removed")

    def test_unique_fork_mapping_supported(self):
        self.git("remote", "set-url", "source", "https://github.com/contributor/widget.git")
        self.git("remote", "add", "base", "ssh://git@github.com/owner/widget.git")
        self.git("config", f"branch.{self.name}.remote", "source")
        self.git("config", f"branch.{self.name}.merge", self.ref)
        self.set_pr(fork=True)
        self.assertEqual(self.first()["status"], "removed")

    def test_wrong_ambiguous_remote_or_fork_identity_retained(self):
        for push in ("https://github.com/owner/other.git", "file:///tmp/other.git"):
            self.git("config", "remote.source.pushurl", push)
            self.preserved("provider")
        self.git("config", "--unset", "remote.source.pushurl")
        self.git("remote", "add", "other", "https://github.com/unrelated/widget.git")
        self.preserved("provider")

    def test_closed_moved_or_duplicate_prs_retained(self):
        good = copy.deepcopy(self.pr)
        mutations = [lambda: self.pr.update(merged=False),
                     lambda: self.pr["head"].update(sha="a" * 40),
                     lambda: self.pr["head"]["repo"].update(id=22),
                     lambda: self.pr["base"].update(ref="release/next"),
                     lambda: self.pr.update(merge_commit_sha=None),
                     lambda: self.rows.append(copy.deepcopy(self.rows[0]))]
        for change in mutations:
            self.pr, self.rows = copy.deepcopy(good), [copy.deepcopy(good)]
            change()
            self.preserved("provider")

    def test_candidate_base_default_retention_and_provider_protection(self):
        def used_as_base(endpoint):
            if "pulls?" in endpoint and "base=" in endpoint:
                return [{"number": 8}]
        self.commands.change = used_as_base
        self.preserved("provider")
        self.commands.change = lambda endpoint: [{"type": "deletion"}] if "/rules/branches/" in endpoint else None
        self.preserved("provider")
        self.commands.change = None
        self.git("config", "--add", "wnz.cleanup.retainRef", self.ref)
        self.preserved("provider")

    def test_wrong_merge_result_or_moving_base_retained(self):
        self.commands.change = lambda endpoint: {"status": "diverged"} if "/compare/" in endpoint else None
        self.preserved("provider")
        count = [0]
        def moved(endpoint):
            if "/git/ref/heads/" in endpoint:
                count[0] += 1
                return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": self.base_tip if count[0] == 1 else "a" * 40}}
        self.commands.change = moved
        self.preserved("provider")

    def flow(self, **changes):
        path = self.repo / ".planning/drafts/delivered/FLOW.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        value = {"schema": 1, "ticket": "delivered", "linear_id": None, "title": "Delivered",
                 "updated_at": "2027-01-01T10:00:00Z", "gsd_quick": None, "plan_revision": 1,
                 "approvals": {"plan": None, "content": None}, "simplicity": [], "reviews": [],
                 "tasks": {}, "baseline": None, "next": "Done",
                 "branches": [self.name], "prs": [7], "status": "done", "step": 13,
                 "steps": {n: {"state": state, "evidence": "Fixture evidence"}
                           for n, state in (("11", "done"), ("12", "skipped"), ("13", "done"))}}
        value.update(changes)
        path.write_text(json.dumps(value))
        return path

    def test_finalized_flow_removed_and_flow_records_preserved(self):
        path = self.flow()
        before = path.read_bytes()
        self.assertEqual(self.first()["status"], "removed")
        self.assertEqual(path.read_bytes(), before)

    def test_incomplete_blocked_active_corrupt_and_ambiguous_flows_retained(self):
        for changes in ({"status": "blocked"}, {"step": 12}, {"branches": ["feature/other"]},
                        {"steps": {"11": {"state": "active"}}}):
            self.flow(**changes)
            self.preserved("flow")
        self.flow().write_text("{")
        self.preserved("changed")

    def test_owner_unknown_claim_and_current_checkout_retained(self):
        self.claim()
        self.preserved("owner")
        self.release()
        result = self.first(repo=self.tree)
        self.assertEqual(result["guard"], "current")
        self.assertTrue(result["merge_verified"])

    def test_positive_release_is_not_process_absence_and_live_cwd_vetoes(self):
        with patch.object(core, "cwd_users", return_value=[123]):
            self.preserved("owner")
        self.claim()
        self.preserved("owner")
        with self.assertRaises(core.Deferred):
            core.transition(self.tree, self.ref, "release", os.getpid(), commands=self.commands, state_directory=self.state)

    def test_owner_anchor_cannot_impersonate_unrelated_process(self):
        with self.assertRaises(core.Deferred):
            core.transition(self.tree, self.ref, "claim", 2, commands=self.commands, state_directory=self.state)

    def test_local_changes_untracked_ignored_empty_dirs_and_hidden_index_retained(self):
        (self.tree / "tracked").write_text("local work")
        self.preserved("data")
        self.git("restore", "tracked", repo=self.tree)
        for name in ("unknown", "ignored/data"):
            path = self.tree / name
            path.parent.mkdir(exist_ok=True)
            path.write_text("keep")
            self.preserved("data")
            path.unlink()
        (self.tree / "ignored").rmdir()
        (self.tree / "empty").mkdir()
        self.preserved("data")
        (self.tree / "empty").rmdir()
        self.git("update-index", "--assume-unchanged", "tracked", repo=self.tree)
        self.preserved("data")

    def test_unique_reflog_history_retained(self):
        (self.tree / "tracked").write_text("abandoned unique work")
        self.git("commit", "-am", "not delivered", repo=self.tree)
        retained_tip = self.git("rev-parse", "HEAD", repo=self.tree).stdout.strip()
        self.git("reset", "--hard", self.tip, repo=self.tree)
        self.preserved("data")
        self.git("branch", "fix", retained_tip)
        self.assertEqual(self.first()["status"], "removed")
        self.assertEqual(self.git("rev-parse", "refs/heads/fix").stdout.strip(), retained_tip)

    def test_locked_or_missing_worktree_retained(self):
        self.git("worktree", "lock", str(self.tree))
        self.preserved("changed")

    def test_partial_removal_keeps_branch_then_reentry_finishes(self):
        original = self.commands.git
        def fault(repo, *args, **kwargs):
            if args[:2] == ("update-ref", "--no-deref"):
                raise core.Deferred("changed", "Fixture interruption before ref CAS")
            return original(repo, *args, **kwargs)
        with patch.object(self.commands, "git", side_effect=fault):
            result = self.first()
        self.assertEqual(result["status"], "deferred")
        self.assertFalse(self.tree.exists())
        self.assertEqual(self.git("rev-parse", self.ref).stdout.strip(), self.tip)
        self.assertEqual(self.first()["status"], "removed")

    def test_remove_failure_never_deletes_branch(self):
        original = self.commands.git
        def fault(repo, *args, **kwargs):
            if args[:2] == ("worktree", "remove"):
                raise core.Deferred("changed", "Fixture native removal refusal")
            return original(repo, *args, **kwargs)
        with patch.object(self.commands, "git", side_effect=fault):
            self.preserved("changed")

    def test_concurrent_hook_defers_promptly(self):
        repository = core.Repository(self.repo, self.commands)
        coordination = core.Coordination(repository, self.state)
        with coordination.locked():
            result = self.run_cleanup()
        self.assertEqual(result["guard"], "busy")
        self.assertTrue(self.tree.exists())

    def test_boundary_tip_identity_owner_and_flow_races_retain_data(self):
        count = [0]
        def moved_identity(endpoint):
            if endpoint == "repos/owner/widget":
                count[0] += 1
                if count[0] > 1:
                    return {"id": 99, "full_name": "owner/widget", "fork": False, "default_branch": "main"}
        self.commands.change = moved_identity
        self.preserved("provider")

    def test_non_topic_and_no_candidates_skip_provider(self):
        for name in ("release/next", "feature", "feat", "fix", "bugfix", "hotfix",
                     "docs", "doc", "chore", "refactor", "test", "perf", "build", "ci", "style"):
            with self.subTest(name=name):
                self.git("branch", "-m", self.name, name)
                self.name = name
                self.ref = "refs/heads/" + name
                self.set_pr()
                self.commands.calls.clear()
                result = self.run_cleanup()
                self.assertEqual(result["status"], "quiet", result)
                self.assertEqual(result["candidates"], [])
                self.assertEqual(self.commands.calls, [])
                self.assertTrue(self.tree.exists())
                self.assertEqual(self.git("rev-parse", self.ref).stdout.strip(), self.tip)
                self.assertIn(self.ref, self.git("worktree", "list", "--porcelain").stdout)
                for action in ("claim", "release"):
                    with self.assertRaises(core.Deferred) as rejected:
                        core.transition(self.tree if action == "claim" else self.repo,
                                        self.ref, action, os.getpid(),
                                        commands=self.commands, state_directory=self.state)
                    self.assertEqual(rejected.exception.reason,
                                     "Only exact eligible refs use this coordination protocol")
                self.assertEqual(self.commands.calls, [])
                self.assertFalse(core.topic(self.ref + "/"))

    def test_unknown_repository_and_unsupported_remote_preserve_without_api(self):
        self.git("remote", "set-url", "source", "/tmp/local.git")
        self.preserved("provider")
        self.assertEqual(self.commands.calls, [])

    def test_bounded_discovery_and_invalid_provider_retained(self):
        self.rows = self.rows * 100
        self.preserved("provider")
        self.rows = [None]
        self.preserved("provider")

    def test_git_environment_does_not_redirect_operations(self):
        with patch.dict(os.environ, {"GIT_DIR": str(self.home / "wrong"), "GIT_WORK_TREE": str(self.home)}):
            self.assertEqual(self.first()["status"], "removed")

    def test_direct_hint_is_verified_with_complete_discovery(self):
        result = core.run_cleanup(self.repo, False, 7, commands=self.commands, state_directory=self.state)
        self.assertEqual(result["candidates"][0]["status"], "eligible")
        calls = self.commands.calls
        self.assertLess(next(i for i, call in enumerate(calls) if call.endswith("/pulls/7")),
                        next(i for i, call in enumerate(calls) if "head=" in call))

    def test_unrelated_legacy_protection_allows_cleanup_but_matching_defers(self):
        def rules(pattern):
            return {"data": {"repository": {"branchProtectionRules": {
                "nodes": [{"pattern": pattern}], "pageInfo": {"hasNextPage": False}}}}}
        self.commands.change = lambda endpoint: rules("feature/*") if endpoint.startswith("query ") else None
        self.preserved("provider")
        self.commands.change = lambda endpoint: rules("main") if endpoint.startswith("query ") else None
        self.assertEqual(self.first()["status"], "removed")

    def test_globs_fail_closed_on_unimplemented_syntax(self):
        self.assertTrue(core.legacy_match("**/delivered", self.name))
        self.assertFalse(core.legacy_match("release/*", self.name))
        with self.assertRaises(core.Deferred):
            core.legacy_match("feature/[a-z]*", self.name)

    def test_no_owner_record_is_unknown_including_unattached_ref(self):
        repository = core.Repository(self.repo, self.commands)
        coordination = core.Coordination(repository, self.state)
        with coordination.locked():
            coordination.data["owners"].clear()
            coordination.save(coordination.data)
        self.preserved("owner")
        self.git("worktree", "remove", str(self.tree))
        self.assertEqual(self.first()["guard"], "owner")
        self.assertEqual(self.git("rev-parse", self.ref).stdout.strip(), self.tip)

    def test_unattached_ref_owner_claim_release_allows_cleanup(self):
        self.git("worktree", "remove", str(self.tree))
        core.transition(self.repo, self.ref, "claim", os.getpid(), commands=self.commands, state_directory=self.state)
        core.transition(self.repo, self.ref, "release", os.getpid(), commands=self.commands, state_directory=self.state)
        self.assertEqual(self.first()["status"], "removed")

    def test_owner_exit_preserves_prior_positive_release(self):
        original = self.commands.run
        def exited(argv, **kwargs):
            if argv[:3] == ["ps", "-p", str(os.getpid())]:
                return subprocess.CompletedProcess(argv, 1, "", "")
            return original(argv, **kwargs)
        with patch.object(self.commands, "run", side_effect=exited):
            self.assertEqual(self.first()["status"], "removed")

    def test_pid_reuse_vetoes_positive_release(self):
        original = self.commands.run
        def reused(argv, **kwargs):
            if argv[:3] == ["ps", "-p", str(os.getpid())]:
                return subprocess.CompletedProcess(argv, 0, "different start time 1\n", "")
            return original(argv, **kwargs)
        with patch.object(self.commands, "run", side_effect=reused):
            self.preserved("owner")

    def test_live_cwd_inventory_errors_never_mean_no_users(self):
        for result in (subprocess.CompletedProcess([], 1, "", ""),
                       subprocess.CompletedProcess([], 0, "", ""),
                       subprocess.CompletedProcess([], 0, "p123\nn(unknown)\n", "")):
            with patch.object(self.commands, "run", return_value=result):
                with self.assertRaises(core.Deferred):
                    # Call the original function, rather than the suite's process seam.
                    CWD_USERS(self.commands, self.tree)

    def test_operation_submodule_and_sparse_state_retained(self):
        admin = Path(self.git("rev-parse", "--absolute-git-dir", repo=self.tree).stdout.strip())
        marker = admin / "MERGE_HEAD"
        marker.write_text(self.tip + "\n")
        self.preserved("data")
        marker.unlink()
        self.git("config", "core.sparseCheckout", "true", repo=self.tree)
        self.preserved("data")

    def test_flow_lock_contention_and_concurrent_inventory_edit(self):
        path = self.flow()
        with core.file_lock(path.with_name("FLOW.json.lock")):
            self.preserved("busy")
        original = core.data_guard
        def changed(repository, snapshot, proof):
            original(repository, snapshot, proof)
            path.write_text(path.read_text() + " ")
        with patch.object(core, "data_guard", side_effect=changed):
            self.preserved("flow")

    def test_ref_cas_retains_concurrent_new_tip(self):
        original = self.commands.git
        def moved(repo, *args, **kwargs):
            if args[:2] == ("update-ref", "--no-deref"):
                self.git("update-ref", self.ref, self.base_tip)
            return original(repo, *args, **kwargs)
        with patch.object(self.commands, "git", side_effect=moved):
            result = self.first()
        self.assertEqual(result["status"], "deferred")
        self.assertEqual(self.git("rev-parse", self.ref).stdout.strip(), self.base_tip)

    def test_new_symbolic_ref_cannot_delete_its_target(self):
        original = self.commands.git
        def symbolic(repo, *args, **kwargs):
            if args[:2] == ("update-ref", "--no-deref"):
                self.git("symbolic-ref", self.ref, "refs/heads/main")
            return original(repo, *args, **kwargs)
        with patch.object(self.commands, "git", side_effect=symbolic):
            self.first()
        self.assertEqual(self.git("rev-parse", "main").stdout.strip(), self.base_tip)

    def test_post_remove_protection_change_preserves_ref_for_retry(self):
        self.commands.change = lambda endpoint: [{"type": "deletion"}] if not self.tree.exists() and "/rules/branches/" in endpoint else None
        result = self.first()
        self.assertEqual(result["guard"], "provider")
        self.assertFalse(self.tree.exists())
        self.assertEqual(self.git("rev-parse", self.ref).stdout.strip(), self.tip)
        self.commands.change = None
        self.assertEqual(self.first()["status"], "removed")

    def test_owner_or_registration_change_before_remove_defers(self):
        original = core.data_guard
        called = [False]
        def moved(repository, snapshot, proof):
            original(repository, snapshot, proof)
            if not called[0]:
                called[0] = True
                self.git("worktree", "lock", str(self.tree))
        with patch.object(core, "data_guard", side_effect=moved):
            self.preserved("changed")

    def test_missing_tools_and_expired_budget_preserve(self):
        original = self.commands.run
        def unavailable(argv, **kwargs):
            if argv[0] == "ps":
                raise core.Deferred("changed", "Required command unavailable or timed out")
            return original(argv, **kwargs)
        with patch.object(self.commands, "run", side_effect=unavailable):
            self.preserved("changed")
        self.commands.deadline = 0
        result = self.run_cleanup()
        self.assertEqual(result["status"], "deferred")
        self.assertTrue(self.tree.exists())

    def test_round_robin_does_not_starve_later_candidates(self):
        for name in ("docs/a", "fix/z", "chore/a"):
            self.git("branch", name, self.tip)
        seen = set()
        for _ in range(3):
            result = self.run_cleanup(False)
            self.assertLessEqual(len(result["candidates"]), 2)
            seen.update(row["ref"] for row in result["candidates"])
        self.assertEqual(seen, {self.ref, "refs/heads/docs/a", "refs/heads/fix/z", "refs/heads/chore/a"})

    def test_round_robin_gives_later_candidate_a_fresh_budget(self):
        slow_ref = "refs/heads/docs/a"
        self.git("branch", "docs/a", self.tip)

        def exhaust_budget(endpoint):
            if endpoint.endswith("/rules/branches/docs%2Fa"):
                self.commands.deadline = 0
                raise core.Deferred("changed", "Command time budget exhausted")

        self.commands.change = exhaust_budget
        first = self.run_cleanup()
        self.assertEqual([row["ref"] for row in first["candidates"]], [slow_ref, self.ref])
        for row in first["candidates"]:
            self.assertEqual(row["status"], "deferred", row)
            self.assertEqual(row["reason"], "Command time budget exhausted", row)
        self.assertTrue(self.tree.exists())
        self.assertEqual(self.git("rev-parse", self.ref).stdout.strip(), self.tip)

        # A later startup receives one fresh operation budget, even while the
        # earlier candidate remains slow. Native cleanup guards still apply.
        self.commands = Provider(self)
        self.commands.change = exhaust_budget
        second = self.run_cleanup()
        self.assertEqual(second["candidates"][0]["ref"], self.ref)
        self.assertEqual(second["candidates"][0]["status"], "removed", second)
        self.assertFalse(self.tree.exists())
        self.assertNotIn(self.ref, self.git("for-each-ref", "--format=%(refname)").stdout)
        self.assertEqual(self.git("rev-parse", slow_ref).stdout.strip(), self.tip)

    def test_multiple_never_enrolled_repositories_and_ancestor_merge_result(self):
        other = self.home / "second ordinary repository"
        subprocess.run(["git", "clone", "--no-hardlinks", str(self.repo), str(other)],
                       capture_output=True, check=True)
        self.git("remote", "set-url", "origin", "https://github.com/owner/widget.git", repo=other)
        self.git("branch", self.name, self.tip, repo=other)
        core.transition(other, self.ref, "claim", os.getpid(), commands=self.commands, state_directory=self.state)
        core.transition(other, self.ref, "release", os.getpid(), commands=self.commands, state_directory=self.state)
        result = self.run_cleanup(repo=other)
        self.assertEqual(result["candidates"][0]["status"], "removed", result)
        self.assertTrue(self.tree.exists())
        (self.repo / "later-base").write_text("later work")
        self.git("add", ".")
        self.git("commit", "-m", "base advanced after merge")
        self.base_tip = self.git("rev-parse", "HEAD").stdout.strip()
        self.assertNotEqual(self.merge_oid, self.base_tip)
        self.assertEqual(self.first()["status"], "removed")

    def test_unavailable_auth_rate_limit_and_incomplete_protections_preserve(self):
        def unauthenticated(endpoint, graphql=False):
            raise core.Deferred("provider", "Fixture authentication or rate limit refusal")
        with patch.object(self.commands, "api", side_effect=unauthenticated):
            self.preserved("provider")
        self.commands.change = lambda endpoint: {"data": {"repository": {"branchProtectionRules": {
            "nodes": [], "pageInfo": {"hasNextPage": True}}}}} if endpoint.startswith("query ") else None
        self.preserved("provider")

    def test_owner_evidence_changed_outside_lock_defers(self):
        original = core.data_guard
        called = [False]
        def tampered(repository, snapshot, proof):
            original(repository, snapshot, proof)
            if not called[0]:
                called[0] = True
                coordination = core.Coordination(repository, self.state)
                value = coordination.load()
                value["owners"][self.ref]["released"] = False
                coordination.save(value)
        with patch.object(core, "data_guard", side_effect=tampered):
            self.preserved("owner")

    def test_submodule_and_skip_worktree_index_flags_preserve(self):
        self.git("update-index", "--skip-worktree", "tracked", repo=self.tree)
        self.preserved("data")
        self.git("update-index", "--no-skip-worktree", "tracked", repo=self.tree)
        self.git("update-index", "--add", "--cacheinfo", "160000," + self.tip + ",nested", repo=self.tree)
        self.preserved("data")

    def test_unrelated_malformed_schema_record_vetoes_inventory(self):
        path = self.flow(branches=["feature/unrelated"], prs=[])
        value = json.loads(path.read_text())
        for key, invalid in (("title", 42), ("status", "invented"), ("schema", True),
                             ("updated_at", "bad"), ("reviews", [{"verdict": "CLEAN"}])):
            broken = copy.deepcopy(value)
            broken[key] = invalid
            path.write_text(json.dumps(broken))
            self.preserved("flow")

    def test_branch_and_declared_pr_flow_association_must_agree(self):
        self.flow(prs=[8])
        self.preserved("flow")

    def test_unknown_claim_participant_vetoes_claim(self):
        with patch.object(core, "cwd_users", return_value=[2]), patch.object(core, "owned_process", return_value=False):
            with self.assertRaises(core.Deferred):
                self.claim()


if __name__ == "__main__":
    unittest.main()
