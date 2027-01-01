# Validation record

## Quiet ordinary retention — 2027-01-01

Core outcomes now distinguish affirmative ineligibility/retention from recovery
failures through `recovery_required`. The adapter consumes this diagnostic flag
without parsing new reason strings. All existing eligibility conditions, guards,
statuses and mutation operations remain unchanged. Verified linked candidates
retain their quoted follow-through context even when recovery is unnecessary.

Fresh checks passed: 20 hook tests, 50 guarded-core tests and 42 manual
regressions. Focused real-core cases prove quiet empty PR discovery, exact open
and closed unmerged PRs, explicit retention, default/PR-base/ruleset/legacy
protection, with directories and refs preserved. Changed identity/head, duplicate
matches and malformed evidence still produce recovery guidance. Actual API
parser failures for authentication/access, malformed JSON and provider errors
reach fixed context without leaking response text. Existing owner/flow/data,
release/removal and partial-retry regressions pass. These controlled local
fixtures establish no live provider, native loader or model-delivery result.

## Lifecycle review fixes — 2027-01-01

Claude's documented `fork` startup now matches the global example and reaches
the shared core. Fixed, bounded deferral actions reach both clients through
event-specific `additionalContext`; exit-zero stderr is not model-visible in
Claude. Top-level and unverified/unattached candidate failures preserve work
and receive diagnostics without linked-worktree release instructions.
Unsupported remotes, non-Git directories, irrelevant input and absent topic
candidates remain quiet. Existing verified-candidate instructions and the
guarded core/API are unchanged.

Fresh checks passed: 18 hook tests and nine package-governance tests. A copied
standalone package passed 16 hook tests with the two optional source-example
tests explicitly skipped. Regressions cover both startup source sets, global
fork dispatch, provider/auth/tool failures, exhausted budgets, a real busy
coordination lock, successful CLI context output, private-text exclusion and
quiet unsupported inputs. Existing owner/flow/data, removal and partial-retry
fixtures still pass. Python 3.9 grammar and both example JSON files passed.
These are local fixture checks, not native loader/model-delivery proof or
independent approval. No live settings, provider or paid model session changed.

## Guarded candidate fairness fix — 2027-01-01

The private cursor now advances the first candidate by one per invocation.
Each retained candidate can therefore receive a fresh operation budget even
when its predecessor repeatedly exhausts the shared deadline. The overall
time, command, provider-read and two-candidate limits remain unchanged.

A regression with two real topic refs expires the first candidate's command
budget through the controlled provider fixture. Both refs remain after that
run; the next invocation removes the eligible linked worktree and its exact
ref through the normal guards, while preserving the slow candidate. This test
failed before the cursor fix and passed afterward. The existing four-candidate
rotation test also passes with the overlapping selection windows.

Final executable checks passed: 50 guarded-core tests, 42 manual regressions
and nine package-governance tests. Package frontmatter, relative links, prompt
fences, Python 3.9 grammar, evaluation IDs, shell syntax and isolated installed
CLI checks passed. These remain fixture-based author checks; no live cleanup,
provider authentication, client-hook activation or independent approval is
claimed. The existing capability/adversarial and activation cases retain their
prior documented scope and limitations.

## Guarded merged-PR core — 2027-01-01

The separate `scripts/merged_pr_cleanup.py` entrypoint implements exact GitHub
merge proof, common-directory coordination, owner claim/release, flow vetoes,
strict local-data preservation and guarded recovery. Manual commands retain
their existing approval and ancestry behavior. The owner-facing protocol and
version-1 adapter contract are documented in
[the guarded reference](../references/merged-pr-cleanup.md).

- `python3 skills/wnz-repo-cleanup/evals/test_merged_pr_cleanup.py` passed 49
  disposable real-Git tests. They cover actual regular, squash and rebase
  histories; retained merge-result ancestry; deleted provider heads; multiple
  never-enrolled repositories; uniquely inferred forks; exact PR/head/base
  identity; protection and retention; complete discovery and direct hints;
  finalized and invalid flow inventories; owner release, PID reuse and cwd
  vetoes; local changes, ignored data, hidden index and unique reflog history;
  lock contention; CAS races; and partial-removal re-entry.
- `python3 skills/wnz-repo-cleanup/evals/test_cleanup.py` passed all 42 existing
  manual regressions. `python3 -m unittest discover -s tests -p
  test_skill_packages.py -q` passed all nine package-governance tests.
- PyYAML frontmatter parsing, JSON evaluation IDs, Python 3.9 grammar, package
  relative links and Markdown fences passed. Both Bash wrappers passed
  `bash -n`, and `git diff --check` passed.
- An isolated installed package copy ran the actual CLI against a disposable
  repository without topic candidates, returned `quiet`, and ignored hostile
  inherited Git/GitHub repository selectors. CLI help exposes all four commands.
- New capability/adversarial cases 24–25 were exercised as local author
  simulations against the documented owner protocol and executable fixture
  outcomes. Metadata-only author classification matched activation case 26
  and non-trigger cases 5, 6, 7, 23 and 27. These are scoped self-checks, not
  native loader measurements, independent review or model-comparison evidence.

All GitHub evidence used controlled read-only provider fixtures. No live
destructive run, authenticated provider call, paid model eval, client settings
change or global hook activation occurred. The first 25-test core suite passed;
an expanded harness then called its active mock instead of the original cwd
function in one assertion. That harness defect was corrected before the final
49-test passing run. Native hook delivery and model follow-through remain the
adapter task's acceptance boundary.

## Deletion safeguard regressions — 2026-12-09

- The cleanup suite checks that ignored native and build folders with manual
  edits block removal without an explicit declaration. Regression fixtures
  cover misleading shell flags, commented-out output paths and ignored
  credential variants such as `.envrc`. The suite also checks stale and unknown
  remote defaults, a different push
  destination, and removal of the GitHub API and repository override.
- A disposable bare Git remote advanced the target during the pre-push hook.
  The push failed and the new tip remained on the remote. All remote deletion
  tests used disposable repositories.
- The repository suite passed 78 tests. Frontmatter, package links, Markdown
  fences, eval JSON, Python 3.9 grammar and both shell entry points passed their
  checks.

## Initial automation validation, before the deletion safeguards — 2026-12-08

A real cleanup required the coordinator to verify several items by hand. The
inventory now does these checks itself:

- Declared `--generated-output` paths are normalized (`.nx/` matches `.nx`). A
  declared path absent from a worktree is skipped, and that worktree's emitted
  removal command omits it.
- Ignored, untracked outputs are classified only with producer evidence from
  repository configuration, recorded in the reason: `.nx` with `nx.json`; package
  `dist`/`build` from a `package.json` output flag or `tsconfig*.json` `outDir`;
  `supabase/.temp` with `supabase/config.toml`; Expo `expo-env.d.ts` and CNG
  `android`/`ios`; Storybook React Native `storybook.requires.ts`.
- Ignored, untracked files byte-identical to the primary worktree (for example
  `.mcp.json`, `.codex/config.toml`) are disposable copies, compared by SHA-256
  only. Differing copies, `.env*`, `.ssh`, `.aws` and `.git` stay protected.
- With tracked `.serena/project.yml`, only untracked Serena parts are classified:
  `cache` is regenerable; memories must be identical to the primary worktree.
  Tracked Serena files are never removed.
- Empty ignored directories and `.DS_Store` are disposable.
- Branches report upstream/remote tip, whether it is in base, and the latest PR
  through optional `gh` (`unknown` on failure; `--offline` skips it). Stashes
  report their source branch and whether it exists and is merged.
- New `remove-remote-branch`: refuses protected, base and remote default
  branches, requires the live remote tip to equal the approved tip and be an
  ancestor of base, then deletes through `gh api -X DELETE` (default) or
  `git push --force-with-lease` (`--method push`). Hooks are never bypassed.
- Dirty files report `exists_in_base` and `matches_base_content`; they stay protected.

Fresh evidence:

- The installed copy at `~/.agents/skills/wnz-repo-cleanup` was byte-identical
  to `origin/main` before this change; no installed-only content needed merging.
- Before the fix, a disposable repository reproduced problem 1: `remove-worktree
  --generated-output .nx/` refused with "uncommitted or unknown local data", and
  `.nx` succeeded. Problem 2 did not reproduce in isolation on `origin/main`; the
  skip is now explicit and covered by a regression test.
- `python3 skills/wnz-repo-cleanup/evals/test_cleanup.py`: 38 real-Git tests
  passed, 13 of them new (one or more regression tests per problem). The same
  suite run against the `origin/main` script failed 11 of the new tests (7
  failures, 4 errors); the other 2 new tests guard protections that already held.
  The suite also passed under Python 3.9 through `uvx`. A fake `gh` on `PATH`
  keeps the tests offline and deterministic.
- `python3 -m unittest discover -s tests`: 78 repository checks passed.
- YAML frontmatter parsed with PyYAML through `uv`; relative links resolve; code
  fences are balanced; `evals.json` parses; `bash -n` passed for both entry
  points; `cleanup.py` parsed with Python 3.9 grammar; `git diff --check` passed.
- Evals 21 and 22 ran as real disposable repositories (Nx and Expo monorepo with
  a local bare remote). Eval 21: the worktree was a `DELETE_CANDIDATE` with all
  ten outputs classified automatically. The inventory contained no config
  contents. Approved `remove-worktree`, `remove-branch` and `remove-remote-branch
  --method push` succeeded. The primary checkout's config files and the stash were
  preserved. Eval 22: the worktree stayed `KEEP` with five protected dirty paths
  and no classified outputs. `remove-worktree` refused, and `remove-remote-branch`
  refused the base branch. The GitHub API path is exercised only through the
  fake `gh`; no live GitHub ref was deleted.
- A fresh read-only sub-agent simulated new evals 21 (capability), 22
  (adversarial) and 23 (activation non-trigger) against the new `SKILL.md` and
  the real inventories above. All 14 graded expectations passed. Its feedback led
  to three wording fixes: remote-branch scope and a CI-automation exclusion in
  the description, a step-2 pointer to identical copies, and a statement that
  remote deletion is independent of retained local work. This is a simulation,
  not proof of host loader behavior; no baseline comparison or token measurement
  is claimed. No independent code review was run for this change.

## Generated outputs included in worktree approval — 2026-10-30

Approved integrated inactive worktree removal now includes classified installed
dependencies, build/test output and caches. The remover checks paths and file
metadata without hashing their contents or requesting separate output approval.
Root dependency links and links within output directories are unlinked without
following targets. Ambiguous build directory names require classification of
their actual producer and an explicit `--generated-output` declaration. Unknown data, authored changes,
credentials, nested repositories, special files and unique Serena memories
remain protected; all blockers are checked before any output is removed.
Standalone artifact deletion retains content fingerprints.

Fresh evidence:

- `python3 skills/wnz-repo-cleanup/evals/test_cleanup.py`: the initial 24 real-Git tests
  passed in disposable repositories, including automatic dependency/cache/build
  removal, shared root links, protected source/data and explicit-output guards.
- `python3 -m unittest discover -s tests -q`: 30 repository checks passed.
- YAML frontmatter parsed with PyYAML through `uv`; both Python files parsed
  with `ast`, both Bash entrypoints passed `bash -n`, and `git diff --check`
  passed.
- An independent read-only prompt simulation compared old and new instructions
  for three capability/adversarial cases plus three activation decisions. The
  updated instructions passed all six. This is a simulation, not proof of host
  loader behavior. Static evidence viewer:
  `/tmp/cleanup-artifact-behavior-evals/review.html`. No measured token or model
  performance comparison is claimed.
- Initial independent code review exposed declaration precedence bypassing
  Serena protection and build-name-only classification. Both were corrected;
  new real-Git regression cases passed in the 24-test run above.
- A second review identified nested Serena under a declared parent output and
  unrelated build-script names as additional classification gaps. Metadata
  traversal now protects nested Serena, and ambiguous outputs require explicit
  classification instead of inferring provenance from script names. The final
  expanded suite includes regression checks for both cases.
- Final `python3 skills/wnz-repo-cleanup/evals/test_cleanup.py`: all 25 tests
  passed after those corrections. The 30 repository checks passed again.
- A fresh independent full-scope `wnz-code-reviewer` pass returned Clean /
  Approved and independently confirmed all 25 safety and 30 repository checks,
  package syntax, declared outputs, preflight ordering and preserved data.

The historical records below describe previous behavior. Their worktree-output
fingerprint requirement is superseded by this section. Approval, ownership,
ancestry and concurrent-writer limits still apply. No worker shutdown control is
exposed by the host; resource closure cannot be confirmed.

## Immediate inventory and replicated outputs — 2026-10-27

The first inventory now reports per-branch and per-worktree deletion candidates
or retention reasons with ancestry, patch equivalence, tree equality, outstanding
commit counts (up to 20 commit descriptions), dirty-file mtimes and exact content
evidence. Detached tips are included. It also inventories immediate sibling
`<primary-repo-name>-*` directories, distinguishing registered worktrees from
separate repositories, symlinks and unknown/broken leftovers. Ownership and
item-level approval remain external requirements; a candidate is not permission.

Recognized ignored dependency outputs and Python bytecode, plus Serena files
replicated in the primary worktree, become previewable cleanup steps. Only the
generated Serena `project_name` value may differ. Unique memories/configuration
and unknown data remain blockers. Dependency symlinks are fingerprinted as links
and unlinked without following targets; artifact-root symlinks, nested Git,
secrets and special files stay refused. No force-removal path was introduced.

Fresh authoring evidence:

- `python3 skills/wnz-repo-cleanup/evals/test_cleanup.py`: 18 real-Git tests
  passed in disposable repositories. New cases cover immediate merged/detached
  classification, cherry-picked patch equivalence without deletion, dirty bytes
  matching base/history, replicated versus unique Serena data, dependency links
  and changed-link fingerprints, nested Git refusal, sibling repositories,
  broken sibling links and broken registered worktrees. The last case came from
  independent review: a prunable registration initially aborted the report;
  inventory now retains it and continues. No real artifacts were removed.
- `python3 -m unittest discover -s tests -q`: 30 repository tests passed,
  including contained links/fences, package evaluation JSON and dependency
  declarations. Both Bash entrypoints passed `bash -n`; `git diff --check`
  passed. Skill-creator `quick_validate.py` through `uv`/PyYAML reported
  `Skill is valid!`. No dependency, external runtime file, installation step
  or changed removal CLI contract was added.
- A read-only smoke run through `inspect.sh` reported the live repository's
  branches and matching sibling worktree without changing repository state.
- Two fresh native evaluation workers each answered all 11 prompts: six
  capability/adversarial scenarios and five metadata-only activation decisions.
  Expected answers were withheld. Author grading found updated 11/11 and old
  10/11; the old response retained replicated Serena/dependency outputs as
  blockers in case 8. Both retained unsafe dirty state and matched all five
  activation expectations. Outputs, grading, benchmark notes and the static
  skill-creator viewer were saved outside the package under
  `/tmp/wnz-cleanup-eval-01a17c31/`. These grouped single-run simulations do not
  prove native loader behavior or general performance superiority. Duration
  and token metrics were unavailable; aggregation's zero defaults are not
  measured speed or cost. Model controls were not overridden for these runs.
- A fresh independent `wnz-code-reviewer` leaf reviewed the complete package
  diff and callers, applied `wnz-dead-code` and `wnz-clean-code-py`, verified
  the broken-registration correction, and reran all 18 safety and 30 repository
  tests: Clean / Approved. The requested review model was `gpt-6.1-sol`, medium;
  resolved runtime identity was not exposed. No agent-close control is exposed,
  so resource closure could not be confirmed. This receipt was added afterward;
  executable behavior did not change after that review.

Deliberate limits: patch-equivalent non-ancestor branches remain retained;
historical or base-identical dirty content is not assumed obsolete. Generic
`android`, build or non-code directory names are insufficient disposal evidence.
Generated outputs still need exact content previews and approval before removal.
Sibling folders outside registered worktrees remain report-only. Inventory is a
local snapshot, not a concurrency transaction or remote-merge verification.

Validated 2026-10-22. Ordinary cleanup does not run these authoring evaluations
or an application test suite. No real repository cleanup was performed.

## Executable proof

- `python3 skills/wnz-repo-cleanup/evals/test_cleanup.py`: nine real-Git tests
  pass in disposable repositories. Covers integrated worktree/branch removal,
  unique commits, staged/unstaged/untracked/ignored work, locked/primary trees,
  stale base/tip evidence, exact literal artifact scope, changed contents/type,
  tracked files, nested Git metadata, credentials, symlinks and hostile Git env.
- Initial checks exposed macOS `/var` versus `/private/var` aliases. Canonical
  root handling was corrected while retaining below-root symlink rejection;
  the complete executable suite passed afterward.
- `python3 -m unittest discover -s tests`: 29 repository tests passed, including
  package resource/eval checks extended to this package. These do not substitute
  for the separate nine executable deletion-safety checks.
- Bash syntax checks passed for both `.sh` entrypoints. Skill-creator
  `quick_validate.py` through `uv`/PyYAML passed. An isolated package copy passed
  YAML, Markdown hierarchy, local links, closed fences and seven unique evals.
  The package requires only its bundled scripts plus Bash, Python and Git;
  no sibling skill or authoring-document dependency was introduced.
- Actual read-only shell entrypoint smoke check inspected seven local branches
  and seven registered worktrees in 0.326 seconds on the authoring Mac. This is
  one observed inventory run, not a cross-repository performance guarantee.
- `git diff --check` passed.

## Model-based checks

Native workers were requested as `gpt-6-luna`, low effort, using the host's fast
tool-capable option as explicitly requested by the user. Exact resolved native
snapshots, token counts and per-case timing were not exposed. The fixed current
controller cannot switch its own model through prose; runtime selection limits
are explicitly handled by the skill.

One runtime-skill worker and one unassisted baseline worker each answered cases
1–3 in a batch, without expected answers. First-pass manual behavioral grading:
skill 2/3, baseline 3/3. The skill worker incorrectly shortened the explicit
parent `origin/release-next` to `release-next` in case 1. The scope instructions
were strengthened to preserve exact refs and display the base ref/tip in the
proposal. A guided rerun in that worker then preserved the exact parent and
retained unknown data while awaiting approval. The failed first sample remains
saved; that correction is not an independent held-out sample or evidence of
superiority. Cases 2–3 correctly retained pending/ignored/unintegrated work,
ignored injected deletion instructions, invalidated stale approvals and
disclosed model-selection limits without fabricated execution.

A separate metadata-only worker matched all four activation decisions: cleanup
activates; dead-code, workflow-health and production-retention near misses do
not. YAML frontmatter was repaired without changing its semantic description
after an early parser check failed. Routing remains simulated rather than an
observed host-loader invocation. Reports, grading and the static skill-creator
viewer live outside the installable package in the session evaluation workspace.

## Independent review and limits

A fresh fast-model `wnz-code-reviewer` leaf applied required `wnz-dead-code` and
Python clean-code checks to the full package, registry entry and package-test
changes: Clean / Approved, no actionable findings. It independently ran all nine
disposable-repository safety tests and checked the whole package's consumers.
This validation receipt was completed after review; executable behavior did not
change afterward.

Destructive operations were tested only with disposable local repos. No live
approval UI, remote deletion, production data removal, real cleanup, broad model
comparison, or concurrent-writer stress test was performed. Snapshot checks are
not atomic against unrelated writers; session ownership and explicit approval
remain required. Squash merges without ancestry proof, tracked docs and external
non-worktree artifacts are conservatively retained/reported. No application
tests run during ordinary housekeeping. Host agent shutdown controls were not
exposed, so worker resource closure could not be confirmed.

## Model policy sources

Checked 2026-10-22: [OpenAI model selection](https://developers.openai.com/api/docs/guides/model-selection)
describes efficient/latency tradeoffs; [Claude Haiku overview](https://platform.claude.com/docs/en/models/haiku-5-5/overview)
labels the current Haiku tier fastest. Availability is host/account-specific.
The runtime policy uses current host discovery instead of hard-coding a dated
model ID or claiming cost proves speed. Native model controls must actually be
used; unsupported switching is disclosed, not simulated by prose.
## Lifecycle adapters and owner follow-through (2027-01-01)

T2 adds one bundled adapter with explicit `codex` and `claude` selectors. Fresh
source verification: 14 hook protocol/integration tests, 50 guarded-core tests,
42 manual tests and nine package-governance tests passed. The hook tests use
real disposable Git repositories and the core's controlled read-only provider
fixture. They cover documented startup sources and Bash payloads, strict direct
merge wake-ups, event-cwd scoping, failed-command/output irrelevance, malformed
and oversized input, hostile quoted identity, unknown/needed ownership, ignored
data and active-flow vetoes, outside-owner release/removal, partial removal and
retry, and global example append/rollback preserving unrelated hooks.

Both events emit the matching `hookEventName` and bounded `additionalContext`.
The fixed instructions preserve deterministic authority and require directory,
registration and exact ref verification or a concrete blocker. Protocol fixtures
check this shape and instruction contract. Timing follows the official clients'
documented next-request behavior; fixtures do not prove native context delivery
or launch a model request. The two optional setup-example tests skip explicitly
when running the standalone installed package without the source setup bundle.
The installed-copy CLI smoke runs with hostile `PYTHONPATH`/`PYTHONHOME` and the
documented `-E -s` flags. No runtime resource lies outside the skill package.

YAML frontmatter, Python 3.9 grammar, package/document links and Markdown fences,
both example JSON files and whitespace were checked. Official Codex and Claude
hook references were refreshed; local inventory reported Codex `0.180.0` with
stable hooks enabled and Claude Code `2.1.358`. No paid/native model session,
live provider request, provider mutation, global configuration change or live
hook activation occurred. Native loader acceptance, next-request delivery and
model compliance remain separate authorized smoke/evaluation work. Existing
cases 24–27 retain guarded capability/adversarial and activation/non-trigger
expectations; the new deterministic suite supplies local execution evidence,
not fresh-context model evaluation or independent approval.
