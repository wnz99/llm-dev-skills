# Optional global merged-PR cleanup hooks

These hooks apply the installed `wnz-repo-cleanup` policy in every supported
GitHub.com repository. They need no repository enrollment, Flow Status panel
or feature-flow record. Installation enables local deletion after exact merge,
ownership and data checks; review this policy before activating it globally.

## Prepare the installed package

Install the complete `wnz-repo-cleanup` skill through your client's skill
discovery. Resolve its absolute directory as `SKILL_DIR`, outside disposable
feature worktrees. Read its bundled `references/merged-pr-cleanup.md` for the
authoritative eligibility, claim/release and recovery contract. The package
requires Python 3.9+, Git, POSIX locks, `ps`, `lsof`, and authenticated `gh`
read access. Test discovery and permissions without deleting anything:

```sh
python3 "$SKILL_DIR/scripts/merged_pr_hook.py" --help
python3 "$SKILL_DIR/scripts/merged_pr_cleanup.py" inspect "$RETAINED_CHECKOUT"
```

`inspect` can update private identity/cursor bookkeeping. It removes no refs or
directories. The policy covers `feature/`, `feat/`, `fix/`, `bugfix/`, `hotfix/`,
`docs/`, `doc/`, `chore/`, `refactor/`, `test/`, `perf/`, `build/`, `ci/` and
`style/` heads with exact merged PRs into `develop`, `staging` or `main`.
Default, integration, protected, retained and other long-lived refs remain
protected. Unsupported or ambiguous remotes and unavailable evidence retain
work. Use `git config --add wnz.cleanup.retainRef refs/heads/feature/keep`
for an exact local retention ref, or add `--global` for a global retention ref.

## Add the optional global entries

Use the [Codex example](merged-pr-hooks.codex.example.json) for the user
`$CODEX_HOME/hooks.json` file (`~/.codex/hooks.json` when unset). Use the
[Claude Code example](merged-pr-hooks.claude.example.json) for the user
`~/.claude/settings.json` file. Both call one installed adapter with an explicit
client selector. These files are fragments, not replacements for existing
configuration. Do not copy them into repositories.

1. Back up the resolved global configuration files privately. Preserve existing
   symlinks by editing their canonical targets. Record the added entries so
   rollback can identify them exactly.
2. Replace `/ABSOLUTE/INSTALLED/wnz-repo-cleanup` with the discovered stable
   package path and `/ABSOLUTE/PYTHON3` with a trusted installed Python executable.
   Keep `-E -s` to ignore Python environment overrides and user site packages
   while allowing the bundled sibling imports. Shell-quote paths containing
   spaces or metacharacters, then JSON-escape the command string.
   Never derive the executable from event data or repository files.
3. Parse the existing JSON and append each example's matcher group to the
   corresponding `hooks.SessionStart` and `hooks.PostToolUse` arrays. Create
   only missing arrays. Reject an unexpected shape instead of replacing it.
   Preserve every prior array item, its order, unrelated key and permission.
   Check for an identical installed entry before appending, to prevent duplicates.
4. Keep the 30-second timeout. The core has a 25-second operation budget and
   nonblocking coordination locks. Codex's `additionalContextLimit: 12000`
   accommodates the adapter's bounded context. Leave unrelated hook settings
   unchanged. Do not add a blocking decision or change client tool permissions.
5. Review the exact configuration diff and parse the result as JSON. Apply the
   client's normal hook trust/review process and start a fresh session. If the
   version, trust state, path or output mechanism cannot be verified, leave
   these entries disabled and report that activation is unavailable.

The protocol was checked against the official [Codex hooks reference](https://developers.openai.com/codex/hooks)
and [Claude Code hooks reference](https://code.claude.com/docs/en/hooks).
Local CLI inventory during implementation reported Codex `0.180.0` and Claude
Code `2.1.358`. Version inventory alone does not prove a native loader accepted
the configuration or delivered model context.

## Understand wake-ups and follow-through

`SessionStart` uses documented sources: `startup`, `resume`, `clear` and
`compact` and `fork` for both clients. Startup catches an external merge and retries
earlier deferrals in the current repository. `PostToolUse` matches the canonical
tool name `Bash` and reads `tool_input.command`. It recognizes a direct
`gh pr merge`, optionally with one positive numeric PR selector and the flags
`--squash`, `--merge`, `--rebase`, `--delete-branch`/`-d`, `--auto`,
`--disable-auto` or `--admin`. Compound commands, wrappers, redirects,
expansions, repository selectors and other syntax wait for startup discovery.

The canonical event `cwd` selects the checkout. Tool workdir arguments, command
text, PR URLs, transcript paths and shell output never select a repository or
authorize deletion. Codex also fires `PostToolUse` for failed Bash commands;
the result remains only a wake-up. Fresh provider and local guards decide
whether any candidate qualifies. Unsupported events, irrelevant commands and
repositories without topic candidates require no provider lookup.

Recognized events report actionable core deferrals through the same bounded
`additionalContext`: fixed actions cover unavailable tools or GitHub evidence,
lookup/command budgets, busy coordination and local safety blockers. Private
reason text and provider output are never rendered as these instructions.
Irrelevant events, non-Git directories, unsupported remotes and absent topic
candidates remain quiet. Owner follow-through still requires a verified merged
linked-worktree candidate. Exit-zero stderr is not model-visible in Claude;
the context channel carries these diagnostics without blocking client control.

For a verified merged linked worktree, both events return `hookSpecificOutput`
with the matching `hookEventName` and `additionalContext`. Fixed instructions
ask the model to inspect ongoing work, ownership, dependent processes/users,
local data and flow finalization. Candidate identities are separate quoted JSON
data. They grant no authority. A needed or uncertain worktree stays in place,
and the model reports the concrete blocker and next safe owner/coordinator action.

When safe, the recorded owner leaves the target and uses a retained checkout
for both shell cwd and tool workdir. Following the installed reference, the
owner publishes release using the same dedicated ancestor process anchor and
runs the guarded core from outside. Unknown/stale owners require recovery;
a shared daemon PID or absent process list cannot establish ownership.
Verify directory absence, absence from `git worktree list --porcelain`, and
absence of the exact local ref with `git show-ref --verify`. Refusal or partial
removal requires a concrete blocker and guarded retry. Active flows and all
ignored/local data remain protected; no force, prune or manual ref deletion
can substitute for the protocol.

Context becomes available on the next model request. The hook starts no model
turn, and successful JSON output does not prove a model consumed or acted on it.
If the client cannot deliver context, report that limitation and retain work
requiring owner action. Missing paths, permissions and malformed input never
authorize bypassing the core.

## Validate and roll back

Before live activation, run `python3 -B skills/wnz-repo-cleanup/evals/test_merged_pr_hook.py`
from this source checkout to include the optional setup-example checks. Also run
the package's `evals/test_merged_pr_cleanup.py` and `evals/test_cleanup.py` with
`python3 -B`. The hook suite uses disposable Git repositories, controlled provider
evidence and seeded configuration round trips. It checks both event shapes and
owner follow-through without sending provider mutations or launching paid model
sessions. A standalone installed package can run its bundled suites; the two
source setup-example checks explicitly skip when this optional setup bundle is
absent. Runtime cleanup and its owner instructions have no setup-bundle dependency.

A native smoke check needs a separately authorized client session with isolated
global configuration, approved hook trust and an approved disposable repository.
Confirm both event names, context delivery at the next request, unknown-owner
retention and outside-checkout release/retry. Do not use a real merged worktree
as the first installation test. No native model session or live global
activation is part of the bundled fixture proof.

To disable the feature, remove only the two matcher groups added for each
client's exact installed adapter command. If a group has since acquired other
handlers, remove only the matching handler and retain the group. Preserve all
previous hooks, ordering and unrelated settings, including later edits.
Parse and inspect the resulting diff, confirm zero remaining references to
this adapter in the affected global entries, then start fresh client sessions.
Use a private backup only after reconciling intervening changes. Rollback
disables future cleanup; it neither restores deleted objects nor deletes private
owner state or feature-flow records.
