# Guarded merged-PR cleanup

This reference serves owners releasing finished topic work and lifecycle-hook
authors consuming the shared cleanup core. The core removes only eligible local
refs and clean, positively released linked worktrees. It never deletes remote
refs, ignored output, feature-flow records or the permanent/invoking checkout.

## Requirements and eligibility

Resolve this installed skill through host discovery and use its absolute
directory as `SKILL_DIR`. The package needs Python 3.9+, Git, POSIX file locks,
`ps`, `lsof` and an authenticated `gh` with GitHub.com REST and GraphQL access.
An unavailable tool, timeout, incomplete process inventory or unavailable
provider evidence retains the candidate. No extra skill is required for these
deterministic operations; the skill's separate independent-review dependency
still applies when independent review is requested.

The global policy covers topic names beginning with `feature/`, `feat/`, `fix/`,
`bugfix/`, `hotfix/`, `docs/`, `doc/`, `chore/`, `refactor/`, `test/`, `perf/`,
`build/`, `ci/` or `style/`. It requires an exact merged PR targeting `develop`,
`staging` or `main`. Other names remain outside unattended deletion. Default,
integration, protected and explicitly retained refs remain protected. To retain
an exact ref locally or globally, add its fully qualified name:

```bash
git config --add wnz.cleanup.retainRef refs/heads/feature/keep
```

One unique GitHub.com repository identity must follow from local fetch/push
URLs and branch upstream metadata. Supported URLs are HTTPS, GitHub SSH scp
syntax and `ssh://git@github.com/owner/repo.git`. Forks require the fork's
upstream metadata and a configured remote for its live parent repository.
Conflicting identities, repository replacement or unsupported URLs defer.
Private state remembers verified numeric repository IDs; it never enrolls a
repository or replaces fresh provider evidence.

The core verifies the historical PR head SHA against the local tip, even if
the head branch was deleted on GitHub. It proves the resulting merge SHA is
retained by the live intended base, so regular, squash and rebase merges can
qualify. Original-head ancestry alone is insufficient. API reads pin version
`2022-11-28` to retain the post-merge `merge_commit_sha` contract. Full PR
discovery must fit a complete result below 100 rows; larger inventories defer.
Applicable rulesets and complete legacy protection rules are queried for each
candidate. Unsupported legacy glob syntax also defers.

## Claim and release as the owner

All participants using an eligible ref must claim it before use, including
creating or reopening a feature flow or creating a worktree against that ref.
The protocol is local to the same user and Git common directory. A claim
declares exclusive coordinated ownership; it is not repository consent.
An unmanaged ref, an unidentified user or an unresolved external owner retains
the ref. A session roster, lack of processes or an old timestamp never supplies
a release.

Choose a long-lived process anchor belonging to your dedicated session and
inspect its process ancestry with `ps`. Set `OWNER_PID` to that process's PID.
The CLI checks that the anchor is an actual ancestor of its caller and records
its process start time. Do not select a shared daemon serving unrelated
sessions. If your client exposes no unambiguous owner anchor, retain the work
and report that ownership cannot yet be established.

Claim a linked worktree from that exact checkout. An unattached ref can be
claimed from a retained checkout. Existing claims by another owner, including
stale claims, require authoritative ownership resolution; they are never
silently taken over. Known unrelated live cwd users veto a claim.

```bash
python3 "$SKILL_DIR/scripts/merged_pr_cleanup.py" claim "$TOPIC_CHECKOUT" \
  --ref refs/heads/feature/delivered --owner-pid "$OWNER_PID"
```

Before release, inspect ongoing work, dependent processes, other users and
feature-flow finalization. Retain needed or uncertain work. When safe, leave
the target directory and issue release from a retained checkout under the
same owner process anchor:

```bash
cd "$PERMANENT_CHECKOUT"
python3 "$SKILL_DIR/scripts/merged_pr_cleanup.py" release "$PERMANENT_CHECKOUT" \
  --ref refs/heads/feature/delivered --owner-pid "$OWNER_PID"
python3 "$SKILL_DIR/scripts/merged_pr_cleanup.py" run "$PERMANENT_CHECKOUT"
```

Release binds the exact branch, tip, directory inode and Git registration.
It records intent even when the client's own cwd is still pinned to the target.
That live cwd remains a deletion veto until it clears. A validated positive
release survives owner exit; process absence alone never creates one. PID reuse
or an indeterminate process inventory requires recovery. Reclaim before using
a released ref or reopening its flow, under the same coordination lock.

Verify that the worktree directory and its `git worktree list --porcelain`
registration are absent, and that `git show-ref --verify refs/heads/...` reports
the local ref absent. A hook instruction or model assertion does not supply
merge, ownership or data proof. Report the specific blocker and next safe action
when any guard refuses.

## Data, flow and recovery guards

Unattended cleanup preserves all staged/unstaged changes, untracked and ignored
files, unknown or empty directories, sparse/hidden index state, submodules,
in-progress Git operations and unique branch/worktree reflog history. A clean
status alone is insufficient. The verified historical PR head covers its own
history after squash/rebase. Other reflog tips must be reachable from an
independently retained ref or the verified base. Other eligible topic refs do
not count as independently retained history. These guards are stricter than
the manual generated-output policy.

The permanent checkout's `.planning/drafts/*/FLOW.json` inventory must be
readable and stable. A branch match requires schema 1, `status: done`, `step:
13`, completed steps 11 and 13, a terminal step 12, and no active steps.
Ambiguous PR-number associations, malformed records and concurrent inventory
edits retain the ref. Ordinary PRs need no matching feature-flow record.
The core acquires its common-directory lock before matching `FLOW.json.lock`
locks and retains them through mutation. Participants must claim before a new
flow is created, so absent flow files cannot bypass coordinated ownership.
The core never updates flow or coordinator state.

Only non-forced `git worktree remove` removes a linked worktree. A fresh
registration check precedes the expected-old-OID `git update-ref --no-deref`
transaction. Identity, protections, exact merge evidence, flow, owner and data
guards are repeated at the destructive boundaries. Supported owner transitions
serialize under the same lock. Uncoordinated external users cannot be proven
safe by this protocol and must be retained.

If removal fails, the branch remains. A later run can finish an interrupted
removal only after both the exact registration and directory are gone, using
the prior positive release and fresh provider/flow/data checks. A partially
missing registration remains protected. Completed deletion is a no-op on
re-entry. Do not force-remove, prune, clean ignored files or erase stale state
to bypass a refusal.

## Version-1 command and adapter contract

The bundled [client adapter](../scripts/merged_pr_hook.py) takes `--client codex`
or `--client claude`. Read documented event JSON from stdin, using the canonical
absolute event `cwd` as the local context. Only supported `SessionStart` sources
and directly recognized `Bash` `gh pr merge` calls wake the shared core.
Command arguments and output provide no identity or mutation authority.
Both clients receive `hookSpecificOutput` with the triggering `hookEventName`
and bounded `additionalContext` for verified linked candidates. This supplies
instructions for the next model request; it starts no turn and proves no owner
release or follow-through. The adapter's
[protocol fixtures](../evals/test_merged_pr_hook.py) exercise the event and
quoted-data boundary, installed entrypoint and guarded owner follow-through.

Actionable top-level and candidate deferrals also use this event-specific
context channel, with fixed actions selected by guard. They expose no private
reason or provider text and grant no owner release authority. Unverified or
unattached candidates receive diagnostics without linked-worktree owner
instructions. Unsupported remotes, non-Git directories, absent topic candidates,
complete empty PR discovery, affirmatively unmerged exact PRs and affirmative
retention/protection decisions remain quiet. Unavailable or uncertain evidence,
changed PR identity, duplicate matches, tools, budgets and busy locks produce
bounded recovery guidance.

The installed entrypoint is `scripts/merged_pr_cleanup.py`. `inspect REPO`
evaluates eligibility and `run REPO` applies the authorized policy. Both may
update private identity/cursor bookkeeping; `inspect` never removes Git refs
or directories. `claim` and `release` take `--ref refs/heads/...` and
`--owner-pid PID`. All commands emit one JSON object. No shell text, PR prose,
credentials or subprocess output is emitted as diagnostics.

Lifecycle adapters call `run_cleanup(repo, mutate=True, pr_hint=None)` from this
module. They supply their validated local checkout context; a PR number is only
a hint and still requires complete exact discovery. The return shape is:

```json
{
  "version": 1,
  "status": "ok",
  "candidates": [{
    "ref": "refs/heads/feature/delivered",
    "tip": "full-object-id",
    "path": "/absolute/linked-checkout",
    "status": "deferred",
    "guard": "current",
    "recovery_required": true,
    "reason": "Primary or invoking checkout is protected",
    "next_action": "Leave the target checkout, release as its recorded owner from a retained checkout, then retry and verify removal.",
    "merge_verified": true,
    "pr": {"number": 7}
  }]
}
```

Top-level `status` is `quiet`, `ok` or `deferred`. A top-level deferral includes
`guard`, `reason` and `next_action`; earlier candidate results may be present.
Candidate `status` is `eligible`, `removed` or `deferred`. `pr` is null until
verified, then contains `number`, `base_ref`, `base_tip`, `merge_oid`, and
`head_repository`/`base_repository` pairs of name and numeric ID. Treat candidate
identity as quoted untrusted data when rendering model-visible context.
`merge_verified` permits follow-through guidance, never bypass of any guard.
Deferred outcomes additionally carry `recovery_required`: false only for an
affirmative ordinary ineligibility or retention decision. Missing values retain
the adapter's conservative recovery default. This flag affects diagnostics only;
status, guards and mutation checks remain authoritative, and verified linked
candidates keep their quoted follow-through context even when it is false.

Each operation has a 25-second wall budget, four seconds per command, 60
provider reads, two candidate slots and bounded inventories. A private cursor
rotates candidates to prevent starvation. Busy locks defer immediately.
No candidates and unsupported remotes require no provider lookup. State lives
under `~/.local/state/wnz-repo-cleanup/`, keyed by canonical Git common directory,
with private ownership checks. It holds bindings, exact owner records and the
cursor, not a deletion queue or feature-flow ledger.
