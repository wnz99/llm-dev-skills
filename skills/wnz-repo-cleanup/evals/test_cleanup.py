"""Run only in temporary repos: real Git and filesystem loss-prevention checks."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/cleanup.py"


class CleanupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="cleanup-check-")
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)
        self.repo = self.home / "repo with spaces"
        self.repo.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.test")
        (self.repo / "tracked.txt").write_text("keep\n")
        (self.repo / ".gitignore").write_text(".cache/\n")
        self.git("add", ".")
        self.git("commit", "-m", "initial")
        self.base = self.git("rev-parse", "HEAD").stdout.strip()
        # Deterministic stand-in for the optional gh integration.
        bin_dir = self.home / "fake bin"
        bin_dir.mkdir()
        fake = bin_dir / "gh"
        fake.write_text('#!/bin/sh\necho "$@" >> "$FAKE_GH_LOG"\n'
                        'if [ -f "$FAKE_GH_RESPONSE" ]; then cat "$FAKE_GH_RESPONSE"; exit 0; fi\n'
                        'exit 1\n')
        fake.chmod(0o755)
        self.gh_log = self.home / "gh.log"
        self.gh_response = self.home / "gh.json"
        self.env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
                    "FAKE_GH_LOG": str(self.gh_log), "FAKE_GH_RESPONSE": str(self.gh_response)}

    def git(self, *args, repo=None):
        return subprocess.run(["git", "-C", str(repo or self.repo), *args],
                              capture_output=True, text=True, check=True)

    def command(self, name, *args, okay=True, env=None):
        result = subprocess.run([sys.executable, str(SCRIPT), name,
                                 str(self.repo), *map(str, args)],
                                capture_output=True, text=True, env=env or self.env,
                                cwd=self.home)
        if okay:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
        return result

    def tree(self):
        worktree = self.home / "feature checkout"
        self.git("worktree", "add", "-b", "done", str(worktree))
        return worktree

    def remove_tree(self, worktree, **kwargs):
        return self.command("remove-worktree", "main", worktree,
                            "--expect-base", self.base, "--expect-tip", self.base,
                            **kwargs)

    def remove_branch(self, name, **kwargs):
        return self.command("remove-branch", "main", name,
                            "--expect-base", self.base, "--expect-tip", self.base,
                            **kwargs)

    def test_clean_merged_worktree_then_branch_removed(self):
        worktree = self.tree()
        (worktree / "tracked.txt").write_text("delivered feature\n")
        self.git("add", "tracked.txt", repo=worktree)
        self.git("commit", "-m", "feature", repo=worktree)
        self.git("merge", "--ff-only", "done")
        self.base = self.git("rev-parse", "main").stdout.strip()
        self.remove_branch("done", okay=False)
        self.remove_tree(worktree)
        self.assertFalse(worktree.exists())
        self.remove_branch("done")
        refs = self.git("for-each-ref", "--format=%(refname)").stdout
        self.assertNotIn("refs/heads/done", refs)
        self.assertEqual(self.git("rev-parse", "main").stdout.strip(), self.base)

    def test_unique_commits_and_dirty_worktree_are_retained(self):
        worktree = self.tree()
        (worktree / "new.txt").write_text("uncommitted work")
        self.remove_tree(worktree, okay=False)
        self.git("add", "new.txt", repo=worktree)
        self.remove_tree(worktree, okay=False)
        self.git("commit", "-m", "unfinished", repo=worktree)
        tip = self.git("rev-parse", "HEAD", repo=worktree).stdout.strip()
        self.command("remove-worktree", "main", worktree, "--expect-base", self.base,
                     "--expect-tip", tip, okay=False)
        self.assertEqual((worktree / "new.txt").read_text(), "uncommitted work")
        scan = json.loads(self.command("inspect", "main").stdout)
        self.assertFalse(next(b for b in scan["branches"] if b["branch"] == "done")["ancestor_of_base"])

    def test_unstaged_and_ignored_data_block_worktree_removal(self):
        worktree = self.tree()
        (worktree / "tracked.txt").write_text("local edit")
        self.remove_tree(worktree, okay=False)
        self.git("restore", "tracked.txt", repo=worktree)
        (worktree / ".cache").mkdir()
        (worktree / ".cache/data").write_text("keep until approved")
        self.remove_tree(worktree, okay=False)
        self.assertTrue((worktree / ".cache/data").exists())

    def test_locked_primary_and_changed_base_are_protected(self):
        worktree = self.tree()
        self.git("worktree", "lock", str(worktree))
        self.remove_tree(worktree, okay=False)
        self.remove_tree(self.repo, okay=False)
        self.command("remove-worktree", "main", worktree, "--expect-base", "0" * 40,
                     "--expect-tip", self.base, okay=False)
        self.remove_branch("main", okay=False)
        self.assertTrue(worktree.exists())

    def test_unmerged_unused_branch_is_protected(self):
        self.git("checkout", "-b", "unfinished")
        (self.repo / "unique.txt").write_text("unique")
        self.git("add", ".")
        self.git("commit", "-m", "unique")
        tip = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("checkout", "main")
        self.command("remove-branch", "main", "unfinished", "--expect-base", self.base,
                     "--expect-tip", tip, okay=False)
        self.assertEqual(self.git("rev-parse", "unfinished").stdout.strip(), tip)

    def test_only_exact_previewed_artifact_removed(self):
        target = self.repo / "scratch [one]"
        target.mkdir()
        (target / "report.md").write_text("temporary output")
        sibling = self.repo / "scratch o"
        sibling.write_text("unrelated")
        preview = json.loads(self.command("preview-artifact", target).stdout)
        self.command("remove-artifact", target, "--expect-sha", preview["sha256"])
        self.assertFalse(target.exists())
        self.assertEqual(sibling.read_text(), "unrelated")
        self.assertEqual((self.repo / "tracked.txt").read_text(), "keep\n")

    def test_changed_content_and_file_type_invalidate_preview(self):
        target = self.repo / "scratch"
        target.write_text("")
        preview = json.loads(self.command("preview-artifact", target).stdout)
        target.unlink()
        target.mkdir()
        self.command("remove-artifact", target, "--expect-sha", preview["sha256"], okay=False)
        (target / "later.txt").write_text("new work")
        self.command("remove-artifact", target, "--expect-sha", preview["sha256"], okay=False)
        self.assertEqual((target / "later.txt").read_text(), "new work")

    def test_tracked_nested_git_secrets_and_external_paths_refused(self):
        self.command("preview-artifact", "tracked.txt", okay=False)
        self.command("preview-artifact", self.home, okay=False)
        target = self.repo / "scratch"
        target.mkdir()
        for name in (".git", ".env"):
            marker = target / name
            marker.write_text("protected fixture")
            self.command("preview-artifact", target, okay=False)
            self.assertTrue(marker.exists())
            marker.unlink()
        (target / "link").symlink_to(self.home)
        self.command("preview-artifact", target, okay=False)

    def test_inspection_resists_inherited_git_environment(self):
        env = {**self.env, "GIT_DIR": str(self.home / "missing.git"),
               "GIT_WORK_TREE": str(self.home)}
        before = (self.repo / ".git/index").read_bytes()
        scan = json.loads(self.command("inspect", "main", env=env).stdout)
        self.assertEqual(scan["repo"], str(self.repo.resolve()))
        self.assertEqual(scan["base_tip"], self.base)
        self.assertEqual((self.repo / ".git/index").read_bytes(), before)

    def scan_tree(self, path, *args):
        scan = json.loads(self.command("inspect", "main", *args).stdout)
        return next(tree for tree in scan["worktrees"] if tree["worktree"] == str(path.resolve()))

    def test_inventory_classifies_merged_and_detached_tips_immediately(self):
        worktree = self.tree()
        self.git("checkout", "--detach", repo=worktree)
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "DELETE_CANDIDATE")
        self.assertTrue(tree["ancestor_of_base"])
        self.assertIn("--expect-tip", tree["removal_command"])
        scan = json.loads(self.command("inspect", "main").stdout)
        main = next(branch for branch in scan["branches"] if branch["branch"] == "main")
        self.assertEqual(main["decision"], "KEEP")
        self.assertIsNone(main["removal_command"])

    def test_patch_equivalent_commit_reported_but_never_force_deleted(self):
        worktree = self.tree()
        (worktree / "feature.txt").write_text("delivered\n")
        self.git("add", ".", repo=worktree)
        self.git("commit", "-m", "feature", repo=worktree)
        tip = self.git("rev-parse", "HEAD", repo=worktree).stdout.strip()
        self.git("merge", "--squash", "done")
        self.git("commit", "-m", "squashed feature")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["patch_equivalent_commits"], [tip])
        self.assertEqual(tree["unique_patch_commits"], [])
        self.assertTrue(tree["same_tree_as_base"])
        self.assertEqual(tree["decision"], "KEEP")
        self.assertIsNone(tree["removal_command"])

    def test_dirty_base_identical_and_historical_content_still_protected(self):
        worktree = self.tree()
        (self.repo / "tracked.txt").write_text("new base\n")
        self.git("commit", "-am", "base changed")
        (worktree / "tracked.txt").write_text("new base\n")
        tree = self.scan_tree(worktree)
        self.assertTrue(tree["dirty_files"][0]["matches_base_content"])
        self.assertTrue(tree["dirty_files"][0]["seen_in_base_history"])
        self.assertIsInstance(tree["dirty_files"][0]["mtime_ns"], int)
        self.assertEqual(tree["decision"], "KEEP")
        (worktree / "tracked.txt").write_text("unique uncommitted edit\n")
        tree = self.scan_tree(worktree)
        self.assertFalse(tree["dirty_files"][0]["matches_base_content"])
        self.assertEqual(tree["decision"], "KEEP")

    def test_replicated_serena_not_blocker_but_unique_memory_is(self):
        (self.repo / ".gitignore").write_text(".serena/\n")
        self.git("commit", "-am", "ignore Serena")
        self.base = self.git("rev-parse", "HEAD").stdout.strip()
        worktree = self.tree()
        for directory in (self.repo, worktree):
            (directory / ".serena/memories").mkdir(parents=True)
            (directory / ".serena/project.yml").write_text(f"project_name: '{directory.name}'\nother: keep\n")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "DELETE_CANDIDATE")
        self.assertEqual(tree["preview_commands"], [])
        (worktree / ".serena/memories/unfinished.md").write_text("unique work")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "KEEP")
        self.assertEqual(tree["generated_outputs"], [])

    def dependency_output(self):
        (self.repo / "package.json").write_text('{}\n')
        (self.repo / "package-lock.json").write_text('{}\n')
        (self.repo / ".gitignore").write_text("node_modules/\n")
        self.git("add", ".")
        self.git("commit", "-m", "dependency inputs")
        self.base = self.git("rev-parse", "HEAD").stdout.strip()
        target = self.repo / "node_modules"
        target.mkdir()
        return target

    def test_dependency_symlinks_unlinked_without_touching_targets(self):
        target = self.dependency_output()
        outside = self.home / "external-package"
        outside.mkdir()
        (outside / "keep.txt").write_text("do not touch")
        (target / "package").symlink_to(outside, target_is_directory=True)
        preview = json.loads(self.command("preview-artifact", target).stdout)
        self.command("remove-artifact", target, "--expect-sha", preview["sha256"])
        self.assertFalse(target.exists())
        self.assertEqual((outside / "keep.txt").read_text(), "do not touch")

    def test_changed_dependency_link_invalidates_preview_and_nested_git_refused(self):
        target = self.dependency_output()
        link = target / "package"
        link.symlink_to(self.home / "missing-one")
        preview = json.loads(self.command("preview-artifact", target).stdout)
        link.unlink()
        link.symlink_to(self.home / "missing-two")
        self.command("remove-artifact", target, "--expect-sha", preview["sha256"], okay=False)
        (target / "nested").mkdir()
        (target / "nested/.git").write_text("preserve repository")
        self.command("preview-artifact", target, okay=False)

    def test_approved_worktree_removes_dependencies_without_content_preview(self):
        self.dependency_output().rmdir()
        worktree = self.tree()
        (worktree / "node_modules").mkdir()
        (worktree / "node_modules/package").symlink_to(self.home / "missing")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "DELETE_CANDIDATE")
        self.assertEqual(tree["generated_outputs"][0]["path"], "node_modules/")
        self.remove_tree(worktree)
        self.assertFalse(worktree.exists())

    def test_generated_caches_builds_and_dependency_root_links_do_not_block(self):
        self.dependency_output().rmdir()
        (self.repo / "package.json").write_text('{"scripts":{"build":"tool build"}}\n')
        (self.repo / ".gitignore").write_text("node_modules/\n.fallow/\ndist/\n")
        self.git("commit", "-am", "output ignores")
        self.base = self.git("rev-parse", "HEAD").stdout.strip()
        worktree = self.tree()
        external = self.home / "shared packages"
        external.mkdir()
        (external / "keep.txt").write_text("shared dependency")
        (worktree / "node_modules").symlink_to(external, target_is_directory=True)
        for name in (".fallow", "dist"):
            (worktree / name).mkdir()
            (worktree / name / "generated.bin").write_bytes(b"generated")
        scan = json.loads(self.command("inspect", "main", "--generated-output", "dist").stdout)
        tree = next(t for t in scan["worktrees"] if t["worktree"] == str(worktree.resolve()))
        self.assertEqual(tree["decision"], "DELETE_CANDIDATE")
        self.command("remove-worktree", "main", worktree,
                     "--expect-base", self.base, "--expect-tip", self.base,
                     "--generated-output", "dist")
        self.assertFalse(worktree.exists())
        self.assertEqual((external / "keep.txt").read_text(), "shared dependency")

    def test_source_and_nested_repositories_block_before_outputs_are_removed(self):
        self.dependency_output().rmdir()
        worktree = self.tree()
        packages = worktree / "node_modules"
        packages.mkdir()
        (packages / "output").write_text("package")
        (worktree / "tracked.txt").write_text("unfinished source")
        self.remove_tree(worktree, okay=False)
        self.assertTrue((packages / "output").exists())
        self.git("restore", "tracked.txt", repo=worktree)
        (packages / ".git").mkdir()
        self.remove_tree(worktree, okay=False)
        self.assertTrue((packages / "output").exists())
        (packages / ".git").rmdir()
        (packages / ".env").write_text("credential fixture")
        self.remove_tree(worktree, okay=False)
        self.assertTrue((packages / ".env").exists())

    def test_explicit_generated_output_is_contained_ignored_and_not_tracked(self):
        worktree = self.tree()
        output = worktree / ".cache"
        output.mkdir()
        (output / "generated").write_text("build output")
        self.remove_tree(worktree, okay=False)
        self.command("remove-worktree", "main", worktree,
                     "--expect-base", self.base, "--expect-tip", self.base,
                     "--generated-output", ".cache")
        self.assertFalse(worktree.exists())

    def test_declaring_authored_or_external_output_does_not_bypass_guards(self):
        worktree = self.tree()
        (worktree / "authored.txt").write_text("unfinished")
        for name in ("authored.txt", "tracked.txt", "../outside", "/tmp/outside"):
            self.command("remove-worktree", "main", worktree,
                         "--expect-base", self.base, "--expect-tip", self.base,
                         "--generated-output", name, okay=False)
        self.assertEqual((worktree / "authored.txt").read_text(), "unfinished")

    def test_declared_serena_cannot_bypass_unique_memory_protection(self):
        (self.repo / ".gitignore").write_text(".serena/\ndist/\n")
        self.git("commit", "-am", "ignore local directories")
        self.base = self.git("rev-parse", "HEAD").stdout.strip()
        worktree = self.tree()
        memory = worktree / ".serena/memories"
        memory.mkdir(parents=True)
        (memory / "design.md").write_text("unique design")
        for name in (".serena", ".serena/memories"):
            self.command("remove-worktree", "main", worktree,
                         "--expect-base", self.base, "--expect-tip", self.base,
                         "--generated-output", name, okay=False)
        self.assertTrue((memory / "design.md").exists())

    def test_build_name_without_producer_is_unknown_data(self):
        (self.repo / ".gitignore").write_text("dist/\n")
        self.git("commit", "-am", "ignore custom directory")
        self.base = self.git("rev-parse", "HEAD").stdout.strip()
        worktree = self.tree()
        (worktree / "dist").mkdir()
        source = worktree / "dist/manual.txt"
        source.write_text("unique authored content")
        self.remove_tree(worktree, okay=False)
        self.assertEqual(source.read_text(), "unique authored content")
        (worktree / "package.json").write_text('{"scripts":{"build":"tsc --outDir lib"}}')
        self.git("add", "package.json", repo=worktree)
        self.git("commit", "-m", "unrelated producer", repo=worktree)
        self.git("merge", "--ff-only", "done")
        self.base = self.git("rev-parse", "HEAD").stdout.strip()
        self.remove_tree(worktree, okay=False)
        self.assertEqual(source.read_text(), "unique authored content")

    def test_declared_parent_cannot_delete_nested_serena(self):
        worktree = self.tree()
        memory = worktree / ".cache/.serena/memories"
        memory.mkdir(parents=True)
        (memory / "unique.md").write_text("unique memory")
        self.command("remove-worktree", "main", worktree,
                     "--expect-base", self.base, "--expect-tip", self.base,
                     "--generated-output", ".cache", okay=False)
        self.assertTrue((memory / "unique.md").exists())

    def test_sibling_folders_include_registered_orphan_and_separate_repo(self):
        registered = self.home / (self.repo.name + "-feature")
        self.git("worktree", "add", "-b", "feature", str(registered))
        orphan = self.home / (self.repo.name + "-leftover")
        orphan.mkdir()
        (orphan / ".git").write_text("gitdir: /nonexistent/registration\n")
        separate = self.home / (self.repo.name + "-other")
        separate.mkdir()
        self.git("init", repo=separate)
        unrelated = self.home / "unrelated"
        unrelated.mkdir()
        broken_link = self.home / (self.repo.name + "-link")
        broken_link.symlink_to(self.home / "missing")
        scan = json.loads(self.command("inspect", "main").stdout)
        siblings = {Path(item["path"]).name: item for item in scan["sibling_directories"]}
        self.assertEqual(siblings[registered.name]["kind"], "registered_worktree")
        self.assertEqual(siblings[orphan.name]["kind"], "unregistered_or_unknown")
        self.assertEqual(siblings[separate.name]["kind"], "separate_repository")
        self.assertEqual(siblings[orphan.name]["decision"], "KEEP")
        self.assertEqual(siblings[broken_link.name]["kind"], "symlink; keep")
        self.assertNotIn(unrelated.name, siblings)

    def test_broken_registered_worktree_does_not_abort_inventory(self):
        worktree = self.tree()
        (worktree / ".git").unlink()
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "KEEP")
        self.assertIsNone(tree["status_including_ignored"])
        self.assertIsNone(tree["removal_command"])
        self.assertTrue(worktree.exists())

    def commit_files(self, files, message="fixture inputs"):
        for name, text in files.items():
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_text(text)
        self.git("add", ".")
        self.git("commit", "-m", message)
        self.base = self.git("rev-parse", "HEAD").stdout.strip()

    def test_declared_output_with_trailing_slash_matches(self):
        self.commit_files({".gitignore": ".nx/\n"})
        worktree = self.tree()
        (worktree / ".nx").mkdir()
        (worktree / ".nx/cache.bin").write_bytes(b"generated")
        tree = self.scan_tree(worktree, "--generated-output", ".nx/")
        self.assertEqual(tree["decision"], "DELETE_CANDIDATE")
        self.assertEqual(tree["generated_outputs"][0]["reason"],
                         "generated output explicitly identified by the caller")
        self.command("remove-worktree", "main", worktree, "--expect-base", self.base,
                     "--expect-tip", self.base, "--generated-output", "./.nx/")
        self.assertFalse(worktree.exists())

    def test_declared_output_missing_in_one_worktree_is_skipped(self):
        self.commit_files({".gitignore": "exports-preview/\n"})
        worktree = self.tree()
        other = self.home / "other checkout"
        self.git("worktree", "add", "-b", "other", str(other))
        (other / "exports-preview").mkdir()
        (other / "exports-preview/out.json").write_text("{}")
        tree = self.scan_tree(worktree, "--generated-output", "exports-preview")
        self.assertEqual(tree["decision"], "DELETE_CANDIDATE")
        self.assertEqual(tree["declared_outputs_absent"], ["exports-preview"])
        self.assertNotIn("--generated-output", tree["removal_command"])
        self.command("remove-worktree", "main", worktree, "--expect-base", self.base,
                     "--expect-tip", self.base, "--generated-output", "exports-preview")
        self.assertFalse(worktree.exists())
        self.command("remove-worktree", "main", other, "--expect-base", self.base,
                     "--expect-tip", self.base, "--generated-output", "exports-preview")
        self.assertFalse(other.exists())

    def test_outputs_with_provable_producers_are_classified(self):
        expo = '{"dependencies":{"expo":"1"},"devDependencies":{"@storybook/react-native":"1"}}'
        self.commit_files({
            ".gitignore": ".nx/\n.temp/\nexpo-env.d.ts\nstorybook.requires.ts\n",
            "nx.json": "{}", "supabase/config.toml": "project_id = 'x'\n",
            "apps/mobile/package.json": expo, "apps/mobile/app.json": "{}"})
        worktree = self.tree()
        outputs = [".nx", "supabase/.temp"]
        for name in outputs:
            (worktree / name).mkdir(parents=True)
            (worktree / name / "generated.bin").write_bytes(b"generated")
        (worktree / "apps/mobile/expo-env.d.ts").write_text("/// <reference types='expo' />")
        (worktree / "apps/mobile/.storybook").mkdir()
        (worktree / "apps/mobile/.storybook/storybook.requires.ts").write_text("export {}")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "DELETE_CANDIDATE", tree["dirty_files"])
        reasons = {o["path"].rstrip("/"): o["reason"] for o in tree["generated_outputs"]}
        for name in outputs + ["apps/mobile/expo-env.d.ts",
                               "apps/mobile/.storybook/storybook.requires.ts"]:
            self.assertIn("producer evidence", reasons[name])
        self.remove_tree(worktree)
        self.assertFalse(worktree.exists())

    def test_expo_native_folders_require_explicit_rebuildability(self):
        self.commit_files({".gitignore": "android/\nios/\n",
                           "app/package.json": '{"dependencies":{"expo":"1"}}',
                           "app/app.json": "{}"})
        worktree = self.tree()
        native_files = ["app/android/MainActivity.java", "app/ios/AppDelegate.swift"]
        for name in native_files:
            path = worktree / name
            path.parent.mkdir(parents=True)
            path.write_text("manual native change\n")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "KEEP")
        self.assertEqual(tree["generated_outputs"], [])
        self.remove_tree(worktree, okay=False)
        for name in native_files:
            self.assertEqual((worktree / name).read_text(), "manual native change\n")
        # A separate fixture state represents outputs whose rebuildability is known.
        for name in native_files:
            (worktree / name).write_text("reproducible output\n")
        declared = ["--generated-output", "app/android/", "--generated-output", "app/ios"]
        self.assertEqual(self.scan_tree(worktree, *declared)["decision"], "DELETE_CANDIDATE")
        self.command("remove-worktree", "main", worktree, "--expect-base", self.base,
                     "--expect-tip", self.base, *declared)
        self.assertFalse(worktree.exists())

    def test_name_only_outputs_without_producer_stay_protected(self):
        self.commit_files({".gitignore": ".nx/\ndist/\nandroid/\nexpo-env.d.ts\n",
                           "app/package.json": '{"dependencies":{"react-native":"1"}}'})
        worktree = self.tree()
        for name in (".nx", "app/dist", "app/android"):
            (worktree / name).mkdir(parents=True)
            (worktree / name / "authored.txt").write_text("unique")
        (worktree / "app/expo-env.d.ts").write_text("unique")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "KEEP")
        self.assertEqual(tree["generated_outputs"], [])
        self.assertEqual(len(tree["dirty_files"]), 4)

    def test_build_config_text_does_not_authorize_discarding_ignored_source(self):
        self.commit_files({
            ".gitignore": "dist/\nbuild/\n",
            "package.json": '{"scripts":{"compare":"diff -d dist reference"}}',
            "tsconfig.json": '{\n  "compilerOptions": {\n    // "outDir": "./build",\n'
                             '    "noEmit": true\n  }\n}\n',
        })
        worktree = self.tree()
        for folder in ("dist", "build"):
            (worktree / folder).mkdir()
            (worktree / folder / "manual.txt").write_text(f"unique {folder} work\n")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "KEEP")
        self.assertEqual(tree["generated_outputs"], [])
        self.remove_tree(worktree, okay=False)
        for folder in ("dist", "build"):
            self.assertEqual((worktree / folder / "manual.txt").read_text(),
                             f"unique {folder} work\n")

    def test_identical_agent_config_copies_are_disposable_by_hash_only(self):
        self.commit_files({".gitignore": ".mcp.json\n.codex/\nnotes.local\n"})
        worktree = self.tree()
        secret = "token-SHOULD-NOT-PRINT"
        for directory in (self.repo, worktree):
            (directory / ".codex").mkdir()
            (directory / ".codex/config.toml").write_text(f"key = '{secret}'\n")
            (directory / ".mcp.json").write_text(f'{{"token":"{secret}"}}')
            (directory / "notes.local").write_text("shared")
        result = self.command("inspect", "main")
        self.assertNotIn(secret, result.stdout)
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "DELETE_CANDIDATE")
        self.assertEqual({o["reason"] for o in tree["generated_outputs"]},
                         {"identical copy retained in primary worktree"})
        (worktree / ".mcp.json").write_text('{"token":"different"}')
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "KEEP")
        self.assertEqual([d["path"] for d in tree["dirty_files"]], [".mcp.json"])
        (worktree / ".mcp.json").write_text(f'{{"token":"{secret}"}}')
        self.remove_tree(worktree)
        self.assertFalse(worktree.exists())
        self.assertTrue((self.repo / ".mcp.json").exists())
        self.assertTrue((self.repo / ".codex/config.toml").exists())

    def test_identical_env_copy_stays_protected(self):
        self.commit_files({".gitignore": ".env*\n"})
        worktree = self.tree()
        names = [".env", ".envrc", ".env-production"]
        for directory in (self.repo, worktree):
            for name in names:
                (directory / name).write_text("SECRET=fixture\n")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "KEEP")
        self.assertEqual(tree["generated_outputs"], [])
        self.remove_tree(worktree, okay=False)
        for name in names:
            path = worktree / name
            preview = self.command("preview-artifact", self.repo / name, okay=False)
            self.assertIn("Protected metadata/credential path", preview.stderr)
            self.assertEqual(path.read_text(), "SECRET=fixture\n")

    def test_serena_untracked_parts_only_with_tracked_project(self):
        self.commit_files({".gitignore": ".serena/cache/\n",
                           ".serena/project.yml": "project_name: x\n"})
        worktree = self.tree()
        (worktree / ".serena/cache/python").mkdir(parents=True)
        (worktree / ".serena/cache/python/symbols.pkl").write_bytes(b"cache")
        (worktree / ".serena/memories").mkdir()
        for directory in (self.repo, worktree):
            (directory / ".serena/memories").mkdir(exist_ok=True)
            (directory / ".serena/memories/shared.md").write_text("same")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "DELETE_CANDIDATE", tree["dirty_files"])
        paths = sorted(o["path"] for o in tree["generated_outputs"])
        self.assertEqual(paths, [".serena/cache/", ".serena/memories/shared.md"])
        (worktree / ".serena/memories/unique.md").write_text("unfinished design")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "KEEP")
        self.assertIn(".serena/memories/unique.md", [d["path"] for d in tree["dirty_files"]])
        (worktree / ".serena/memories/unique.md").unlink()
        self.remove_tree(worktree)
        self.assertFalse(worktree.exists())
        self.assertEqual((self.repo / ".serena/project.yml").read_text(), "project_name: x\n")

    def test_empty_ignored_directories_and_ds_store_are_disposable(self):
        self.commit_files({".gitignore": "data/\n"})
        worktree = self.tree()
        (worktree / "data/nested").mkdir(parents=True)
        (worktree / "data/.DS_Store").write_bytes(b"finder")
        (worktree / ".DS_Store").write_bytes(b"finder")
        tree = self.scan_tree(worktree)
        self.assertEqual(tree["decision"], "DELETE_CANDIDATE", tree["dirty_files"])
        reasons = {o["path"]: o["reason"] for o in tree["generated_outputs"]}
        self.assertEqual(reasons["data/"], "empty ignored directory")
        self.assertEqual(reasons[".DS_Store"], "macOS Finder metadata")
        (worktree / "data/nested/rows.csv").write_text("authored")
        self.assertEqual(self.scan_tree(worktree)["decision"], "KEEP")
        (worktree / "data/nested/rows.csv").unlink()
        self.remove_tree(worktree)
        self.assertFalse(worktree.exists())

    def remote(self):
        remote = self.home / "remote.git"
        subprocess.run(["git", "init", "--bare", "-b", "main", str(remote)],
                       capture_output=True, check=True)
        self.git("remote", "add", "origin", str(remote))
        self.git("push", "-u", "origin", "main")
        self.git("fetch", "origin")
        return remote

    def test_branch_remote_and_pull_request_evidence(self):
        self.remote()
        self.git("branch", "done")
        self.git("push", "-u", "origin", "done")
        self.gh_response.write_text(json.dumps([
            {"number": 7, "state": "MERGED", "headRefName": "done",
             "headRefOid": self.base, "mergedAt": "2026-12-01T00:00:00Z"}]))
        scan = json.loads(self.command("inspect", "main").stdout)
        done = next(b for b in scan["branches"] if b["branch"] == "done")
        self.assertEqual(done["remote"]["upstream"], "origin/done")
        self.assertEqual(done["remote"]["remote_tip"], self.base)
        self.assertTrue(done["remote"]["remote_tip_in_base"])
        self.assertEqual(done["remote"]["pull_request"]["number"], 7)
        self.assertEqual(done["remote"]["pull_request"]["state"], "MERGED")
        self.assertIn("remove-remote-branch", done["remote"]["remote_removal_command"])
        main = next(b for b in scan["branches"] if b["branch"] == "main")
        self.assertNotIn("remote_removal_command", main["remote"])
        self.gh_response.unlink()
        scan = json.loads(self.command("inspect", "main").stdout)
        done = next(b for b in scan["branches"] if b["branch"] == "done")
        self.assertEqual(done["remote"]["pull_request"], "unknown")
        self.assertTrue(scan["pull_request_source"].startswith("unknown"))
        self.gh_log.write_text("")
        scan = json.loads(self.command("inspect", "main", "--offline").stdout)
        self.assertEqual(self.gh_log.read_text(), "")
        self.assertEqual(scan["pull_request_source"], "skipped (--offline)")

    def test_stash_reports_source_branch_state(self):
        worktree = self.tree()
        (worktree / "tracked.txt").write_text("stashed edit\n")
        self.git("stash", "push", "-m", "wip", repo=worktree)
        stash = json.loads(self.command("inspect", "main").stdout)["stashes"][0]
        self.assertEqual(stash["source_branch"], "done")
        self.assertTrue(stash["source_branch_exists"])
        self.assertTrue(stash["source_branch_merged"])
        self.assertTrue(stash["decision"].startswith("KEEP"))
        self.remove_tree(worktree)
        self.remove_branch("done")
        stash = json.loads(self.command("inspect", "main").stdout)["stashes"][0]
        self.assertFalse(stash["source_branch_exists"])
        self.assertIsNone(stash["source_branch_merged"])
        self.assertEqual(self.git("stash", "list").stdout.count("\n"), 1)

    def remove_remote(self, name, tip, *extra, okay=True):
        return self.command("remove-remote-branch", "main", name, "--expect-base", self.base,
                            "--expect-tip", tip, *extra, okay=okay)

    def remote_heads(self, remote):
        return subprocess.run(["git", "-C", str(remote), "for-each-ref", "--format=%(refname)"],
                              capture_output=True, text=True, check=True).stdout

    def test_remove_remote_branch_requires_unchanged_integrated_tip(self):
        remote = self.remote()
        self.git("branch", "done")
        self.git("checkout", "-b", "ahead")
        (self.repo / "extra.txt").write_text("unmerged")
        self.git("add", ".")
        self.git("commit", "-m", "unmerged")
        ahead = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("checkout", "main")
        self.git("push", "origin", "done", "ahead")
        self.remove_remote("main", self.base, okay=False)
        self.remove_remote("ahead", ahead, okay=False)
        self.remove_remote("done", ahead, okay=False)
        self.assertIn("refs/heads/done", self.remote_heads(remote))
        self.remove_remote("done", self.base)
        self.assertNotIn("refs/heads/done", self.remote_heads(remote))
        self.assertIn("refs/heads/ahead", self.remote_heads(remote))
        self.assertIn("refs/heads/main", self.remote_heads(remote))

    def test_remove_remote_branch_checks_live_default_and_refuses_unknown_default(self):
        remote = self.remote()
        self.git("remote", "set-head", "origin", "main")
        self.git("config", "receive.denyDeleteCurrent", "ignore", repo=remote)
        self.git("push", "origin", "HEAD:refs/heads/production")
        self.git("symbolic-ref", "HEAD", "refs/heads/production", repo=remote)
        result = self.remove_remote("production", self.base, okay=False)
        self.assertIn("default remote branch", result.stderr)
        self.assertIn("refs/heads/production", self.remote_heads(remote))
        self.git("symbolic-ref", "HEAD", "refs/heads/missing", repo=remote)
        result = self.remove_remote("production", self.base, okay=False)
        self.assertIn("Cannot establish the live remote default branch", result.stderr)
        self.assertIn("refs/heads/production", self.remote_heads(remote))

    def test_remove_remote_branch_refuses_unverified_destinations_and_api(self):
        remote = self.remote()
        self.git("push", "origin", "HEAD:refs/heads/done")
        self.gh_response.write_text("")
        self.remove_remote("done", self.base, "--github-repo", "owner/name", okay=False)
        self.remove_remote("done", self.base, "--method", "api", okay=False)
        self.assertFalse(self.gh_log.exists())
        self.git("remote", "set-url", "--push", "origin", str(self.home / "other.git"))
        result = self.remove_remote("done", self.base, okay=False)
        self.assertIn("same fetch and push URL", result.stderr)
        self.assertIn("refs/heads/done", self.remote_heads(remote))

    def test_remove_remote_branch_retains_tip_advanced_during_push(self):
        remote = self.remote()
        self.git("push", "origin", "HEAD:refs/heads/done")
        self.commit_files({"advanced.txt": "new work\n"})
        self.git("push", "origin", "HEAD:refs/heads/other")
        hook = self.repo / ".git/hooks/pre-push"
        hook.write_text('#!/bin/sh\ngit -C "$2" update-ref refs/heads/done refs/heads/other\n')
        hook.chmod(0o755)
        result = self.remove_remote("done", self.git("rev-parse", "HEAD^").stdout.strip(),
                                    okay=False)
        self.assertRegex(result.stderr, "incorrect old value provided|cannot lock ref")
        self.assertEqual(self.git("rev-parse", "refs/heads/done", repo=remote).stdout.strip(),
                         self.base)

    def test_dirty_untracked_file_reports_base_presence_but_stays_protected(self):
        worktree = self.tree()
        self.commit_files({"added.txt": "from base\n"}, "base adds file")
        (worktree / "added.txt").write_text("from base\n")
        (worktree / "other.txt").write_text("unique\n")
        tree = self.scan_tree(worktree)
        files = {d["path"]: d for d in tree["dirty_files"]}
        self.assertTrue(files["added.txt"]["exists_in_base"])
        self.assertTrue(files["added.txt"]["matches_base_content"])
        self.assertFalse(files["other.txt"]["exists_in_base"])
        self.assertFalse(files["other.txt"]["matches_base_content"])
        self.assertEqual(tree["decision"], "KEEP")


if __name__ == "__main__":
    unittest.main()
