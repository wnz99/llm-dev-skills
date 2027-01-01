# Installation handbook

Install this collection for local Claude Code and Codex sessions, then add the
optional Herdr Flow Status dashboard if you want a panel for development flows.
The skills work independently of the dashboard.

## Before you install

Use an installed, authenticated Claude Code or Codex client. Review the
selected skill's `SKILL.md` and bundled files before allowing it to run tools.
You need Git to clone this repository; the optional Skills CLI needs Node.js
22.20 or later and `npx`. Manual installation needs neither Node.js nor Bun.

Clone the canonical source to a persistent location:

```sh
git clone https://github.com/wnz99/llm-dev-skills.git
cd llm-dev-skills
```

Keep this checkout if you install Flow Status: Herdr links to its plugin
directory rather than copying it.

## Choose skills and dependencies

Use the [skill catalog](../README.md#skills) to choose a starting point.
Install each selected skill's complete directory, including bundled scripts,
references and assets. Also install its required skills explicitly; do not
assume an installer resolves skill dependencies.

| Selected skill | Required skills or tools |
| --- | --- |
| Review/audit modes of `wnz-code-reviewer`, `wnz-plan-reviewer`, `wnz-plan-simplicity-review`, `wnz-dead-code`, language clean-code skills, `wnz-doc-write-expert`, `wnz-test-quality`, `wnz-repo-health`, `wnz-pr-release-notes`, `wnz-llm-assist`, `wnz-cross-review-pr` | `wnz-independent-review`; fresh native child without inherited author/controller history, with reliable identity and isolation evidence |
| Review dispatches from `wnz-phase-executor`, `wnz-agent-coordinator`, `wnz-implementation-planner`, `wnz-task-implementer`, or a separately requested `wnz-repo-cleanup` review | `wnz-independent-review` before affected review; author checks and operational inventory remain local |
| `wnz-code-reviewer`, `wnz-implementation-planner`, `wnz-plan-reviewer`, `wnz-task-implementer`, `wnz-clean-code-js`, `wnz-clean-code-py`, `wnz-clean-code-rust` | `wnz-dead-code` |
| `wnz-phase-executor` | `wnz-implementation-planner`, `wnz-plan-reviewer`, `wnz-task-implementer`, `wnz-code-reviewer`, `wnz-dead-code`; Python 3 on macOS or Linux for its bundled ledger command; native fresh workers without inherited history and reliable worker identity evidence; `beads` and a compatible `bd` CLI for new formal feature flows |
| `wnz-llm-assist` | Installed and authenticated CLI for the selected external provider; normally Claude from Codex, or Codex from Claude. Review/verification requires `wnz-independent-review`, the applicable domain skill (`wnz-code-reviewer` for code or `wnz-plan-reviewer` for plans), and its transitive dependencies. Ordinary authoring does not require review qualification. |
| `wnz-cross-review-pr` | CLIs for selected external reviewers, plus authenticated GitHub CLI (`gh`) for PR work |
| `wnz-pr-release-notes` | Authenticated GitHub CLI (`gh`) |
| PR/MR creation or whole-description preparation from `wnz-code-reviewer` | `wnz-ship`, discovered before shipping; missing dependency blocks publication, not read-only review or existing-PR comments |
| `wnz-ship` | Git and an authenticated supported platform CLI/API; no required sibling skills |
| `wnz-agent-coordinator` | Operational coordination has no required sibling skill; optional `llm-bus` or native messaging. Review dispatch requires `wnz-independent-review`; executor/reviewer handoffs require discovery of the selected skill and its declared dependencies before invocation. |

Other requirements remain defined by each package. For clarification
interviews, `wnz-implementation-planner` and `wnz-phase-executor`
also require `wnz-grill-me` when the user accepts or explicitly requests the
interview. Install it alongside those skills to enable that path. Clear
requirements and direct clarification answers do not require it.

For structured code review with `wnz-cross-review-pr`, also install `wnz-code-reviewer` and
`wnz-dead-code`. Every review follows shared native isolation; external CLI
execution alone cannot replace it. Each `SKILL.md`
remains authoritative about when a dependency is needed and what optional
fallbacks exist. Missing required dependencies block the affected work.

## Install shared skills

Keep one canonical copy under `~/.agents/skills/`. Codex reads this user
location. Claude Code reads personal skills under `~/.claude/skills/` and
supports symlinks to the canonical copy. See the official
[Codex skill locations](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)
and [Claude Code skill locations](https://code.claude.com/docs/en/skills#where-skills-live).

### Manual installation

From this repository's root, install a review skill and its required dependencies:

```sh
mkdir -p "$HOME/.agents/skills" "$HOME/.claude/skills"
for skill in wnz-code-reviewer wnz-dead-code wnz-independent-review; do
  if [ -e "$HOME/.agents/skills/$skill" ] || [ -L "$HOME/.agents/skills/$skill" ] ||
     [ -e "$HOME/.claude/skills/$skill" ] || [ -L "$HOME/.claude/skills/$skill" ]; then
    printf 'Already installed; compare before updating: %s\n' "$skill"
    continue
  fi
  cp -R "skills/$skill" "$HOME/.agents/skills/$skill"
  ln -s "$HOME/.agents/skills/$skill" "$HOME/.claude/skills/$skill"
done
```

Replace the names with your chosen skills and all their dependencies.
For Codex only, omit the Claude directory, Claude-specific collision checks
and `ln` command. Keep the canonical directory's collision checks.
For an existing canonical copy, inspect it first and add only a missing Claude
link after confirming that the link destination is unused. Do not overwrite
an existing directory or link merely to make discovery succeed.

### Skills CLI alternative

The [Skills CLI](https://github.com/vercel-labs/skills) can select packages
and create agent discovery links. Inspect its current help before installing:

```sh
npx skills --help
npx skills add wnz99/llm-dev-skills --list
npx skills add wnz99/llm-dev-skills -g --agent codex claude-code \
  --skill wnz-code-reviewer wnz-dead-code wnz-independent-review
```

The `codex` target uses `~/.agents/skills/`; selecting `claude-code` too adds
Claude's discovery link when you choose symlink installation. Check the
proposed paths before accepting. Avoid `--copy`
when you want both clients to share one copy. To select the whole collection,
replace the entire `--skill` clause with `--skill '*'`. Individual selection uses
`--skill`, not an assumed repository subpath.

## Verify discovery and use

Check that each installed skill has its complete package and that Claude's
link resolves to it. For the review example:

```sh
test -f "$HOME/.agents/skills/wnz-code-reviewer/SKILL.md"
test -f "$HOME/.agents/skills/wnz-dead-code/SKILL.md"
test -f "$HOME/.agents/skills/wnz-independent-review/SKILL.md"
ls -ld "$HOME/.claude/skills/wnz-code-reviewer" "$HOME/.claude/skills/wnz-dead-code" "$HOME/.claude/skills/wnz-independent-review"
```

Start a new session in each client you use. Ask it to list the installed
`wnz-code-reviewer`, `wnz-dead-code`, and `wnz-independent-review` skills and report their resolved paths.
Then request a bounded task, such as “Use wnz-code-reviewer to review my local
changes.” File existence alone does not prove client discovery. If a skill is
missing, check the client location, symlink target, permissions and duplicate
names before reinstalling. A missing dependency must not silently skip a gate.

### Verify the executor ledger command

When installing or updating `wnz-phase-executor`, include its complete package,
especially `scripts/ledger.py` and `references/ledger-usage.md`. The ledger
command uses Python's standard library and POSIX file locking; it needs no pip
packages, Bun, or dashboard installation. Check it without creating a flow:

```sh
python3 "$HOME/.agents/skills/wnz-phase-executor/scripts/ledger.py" --help
```

The installed [ledger reference](../skills/wnz-phase-executor/references/ledger-usage.md)
owns initialization, lifecycle commands, timestamp recovery and dashboard
synchronization. For new formal flows, also discover the `beads` skill from
`steveyegge/beads` and check the verified CLI route using version/help. Confirm
the helper exposes `--context`, `prepare-registration`, `register` and `sync`.
These checks create no workspace, ticket or ledger. Historical formal records
remain read-only without Beads. Standalone use supports explicit reviewed
Markdown history import with `init --history`; retain unknown times as `null`.
Installing an update does not migrate active flows or modify their records.
Stage the complete package and workflow together before activation, preserving
intentional local differences and private rollback copies. Finish the rollout
under its original tooling before enabling the pair for future formal flows.
Rollback preserves new artifacts and freezes formal writes until compatible
tooling is restored. Load the updated package in a new client session before use.

## Update without losing local changes

Install `wnz-update` like any other package. Say “Update wnz locally” to update
all installed WNZ packages on the current machine, or “Check wnz version” for
a read-only comparison. Remote updates require an explicit request such as
“Update wnz on all systems” or “Update wnz on Home London”, configured Herdr
machines, and working SSH access. No daemon or automatic synchronization runs.

The repository's root `VERSION` is the single collection release version.
`wnz-update` records it with the source commit and package fingerprints in
`~/.agents/wnz-installation.json` only after a complete successful machine update.
It preserves local modifications, checks dependency closure, and maintains
backups under `~/.agents/wnz-backups/`. Unversioned installs are matched against
upstream history; unknown or modified packages block that machine's update.
Independent runtime copies must be reconciled before updating. The Skills CLI
lock file is not authoritative for manually updated WNZ packages.

For maintainers: bump `VERSION` whenever skill package contents or dependency
metadata change. Use patch versions for fixes, minor versions for additions,
and major versions for incompatible changes. There are no per-skill versions.
Keep the updater's bundled dependency inventory aligned with skill declarations.
An update covers currently installed packages and their prerequisites; it does
not install every available skill or deploy the optional Flow Status plugin.

For manual maintenance without `wnz-update`:

Compare installed packages with the matching `skills/<name>/` directories
before replacing them. Back up intentional local adaptations outside the
installed skill folders, update the source checkout, and reconcile differences.
For example, inspect a package from the repository root with:

```sh
git pull --ff-only
diff -ru skills/wnz-code-reviewer "$HOME/.agents/skills/wnz-code-reviewer"
```

A nonzero `diff` exit status can mean differences were found. Review them
before copying or rerunning the selected Skills CLI installation command.
Update dependencies with their consumers, preserve valid discovery links,
and verify both clients again. Avoid leaving multiple installed packages with
the same skill name.

## Optional Flow Status plugin

For system-wide local cleanup after verified PR merges, see the optional
[merged-PR hook setup](../plugins/flow-status/setup/MERGED-PR-CLEANUP.md).
It covers Codex and Claude Code without repository enrollment and includes
ownership safeguards, isolated validation and rollback. It works independently
of the Flow Status panel and workflow installation below.

Flow Status is a read-only Herdr panel. It shows a flow's next action, phases
and tasks, their recorded summaries, and recorded elapsed and finish times.
Elapsed time includes pauses and review loops. Missing historical summaries
or timestamps remain unknown; the panel does not reconstruct them.

### Install the panel

Requirements: macOS or Linux, Git, Bun 1.3.13+, and Herdr 0.9.1+. From the
plugin directory in your persistent checkout:

```sh
cd plugins/flow-status
bun install --frozen-lockfile
herdr plugin link "$PWD" --enabled
```

This registers `herdr.flow-status` once per Herdr machine. It does not install
the skills or create development flow records. The
[plugin README](../plugins/flow-status/README.md) owns the panel and record
reference.

### Set up the flow producer

The panel reads records written by a workflow coordinator. Install the
workflow in one of two modes:

- **Global:** one workflow for every Git repository on the machine. A short
  trigger in each client's global instructions loads it when you start
  discussing a feature.
- **Local:** one repository, loaded through that repository's private client
  configuration.

Ask Claude Code or Codex to run the bundled setup prompt. For a local install,
run it from the target Git repository:

```text
Read /absolute/path/to/llm-dev-skills/plugins/flow-status/setup/PROMPT.md and follow its prompt to set up the standard development flow for both Claude Code and Codex in MODE install mode. BUNDLE_ROOT is /absolute/path/to/llm-dev-skills/plugins/flow-status.
```

Replace both paths with your persistent checkout's actual location, and
`MODE` with `global` or `local`. Setup checks the workflow's required skills,
including `wnz-plan-simplicity-review`, and preserves repository policy. Both
clients share one workflow file. GSD is optional: without it, the workflow
writes its own GSD-style record under `.planning/quick/` and
`.planning/STATE.md`. Follow the
[setup procedure](../plugins/flow-status/setup/PROCEDURE.md) for each mode's
files, client trust/restart requirements and loaders in linked worktrees.

Setup does not start a feature or create a sample flow. After setup, discuss
your task and explicitly choose formal planning to create a real flow.
The coordinator maintains its `FLOW.json` record under
`.planning/drafts/<flow-id>/` in the primary Git worktree and validates updates.
Choose a stable local ID such as `cache-cleanup`; no external ticket is needed.
Schema 1 stores this ID in `ticket`. Keep `linear_id` absent or `null`, and
`prs: []`, for local-only work.

The dashboard summarizes workflow state. The executor's canonical ledger and
detailed reports remain authoritative for execution gates and resume.
For new formal flows, initialize one schema-2 PENDING ledger before review,
reserving a literal Beads ID per plan task without creating tickets. After
approval, step 8 provisions private project storage only when needed and
registers the full approved graph in that same ledger before GSD copying or
dispatch. Beads owns current task status; the helper owns guarded transitions,
accepted timing evidence and schema-1 projection. Phase, review and approval
metadata remain coordinator-owned. Approved amendments preserve identities,
retire removed tasks and reconcile the graph before execution resumes. After
updating the executor, re-render the installed global or local workflow from
the current setup templates. Preserve historical formal records as read-only;
the dashboard and validator continue to read them without Beads. Standalone
executor lifecycle and optional `--flow` projection remain supported.

### Open and check the panel

Run `herdr agent list` and identify the intended session, project and visible
pane. Set `PANE` to that verified pane ID and `PROJECT_CWD` to its actual
checkout path. Check your installed CLI with `herdr plugin pane open --help`,
then open an offline panel:

```sh
herdr plugin pane open --plugin herdr.flow-status --entrypoint flow \
  --placement split --direction right --target-pane "$PANE" \
  --cwd "$PROJECT_CWD" --env HERDR_FLOW_STATUS_OFFLINE=1 --focus
```

Verify the expected branch and flow. Use `j`/`k` to select flows, `d` to show
completed flows, PageUp/PageDown to scroll, `r` to refresh and `q` to quit.
Local records reload every 30 seconds. An empty panel can mean no real flow
has been created yet. Reopen existing panes after updating the plugin.

For a standalone terminal, run this from `plugins/flow-status`:

```sh
bun src/main.ts --cwd /absolute/path/to/project --offline
```

Local operation needs no Linear or GitHub credentials. Enable live sources
only when wanted: attached PRs use existing `gh` authentication; explicitly
linked Linear issues use `LINEAR_API_KEY` in the Herdr server environment.
Follow the [live-source procedure](../plugins/flow-status/setup/PROCEDURE.md#plugin-and-optional-live-sources)
before removing offline mode. Keep credentials out of Git, command arguments
and Herdr `--env`; missing credentials are shown as unavailable.
