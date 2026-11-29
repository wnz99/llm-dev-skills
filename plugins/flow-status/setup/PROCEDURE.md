# Install the development flow

This procedure installs private instructions for Claude Code and Codex. It does not modify any project's tracked development policy or begin a feature. Use `PROMPT.md` when delegating the procedure to an agent.

## Choose the install mode

Ask the user which mode to install unless the request already names one:

- **Global**: one workflow for every Git repository on this machine. Setup renders the workflow under `~/.agents/feature-flow/` and adds a short trigger to each client's global instructions. The flow starts to apply when the user begins discussing a feature in any repository; repository-specific values are resolved when the flow runs.
- **Local**: one repository. Setup renders the workflow into that repository's private files and loads it through repository-local client configuration. Repository-specific values are resolved during setup.

A repository with a local install keeps it. The global trigger skips its read when the primary worktree has `.agents/feature-flow/WORKFLOW.md`, or the repository's local Claude import or Codex loader points to a repository-local workflow. Sections below apply to both modes unless they name one.

A flow tracks local work and needs no Linear issue or remote ticket service. New formal flows require Beads task tickets; private project storage is the default when existing storage is absent or unauthorized. Choose a stable local flow ID such as `cache-cleanup`. Schema 1 stores that required ID in its historical `ticket` key; normally use the same ID for `.planning/drafts/<flow-id>/`. `linear_id` is optional: omit it or use `null` when unlinked. `prs: []` means no attached PRs; explicit PRs also work without Linear. Never derive a Linear association from a local ID, folder, title or branch. Existing linked records require no migration.

## Inputs and inventory

Required inputs are the absolute canonical plugin directory (`FLOW_PLUGIN_ROOT`) and, in local mode, the target Git repository. Use macOS or Linux, Git, Bun 1.3.13 or newer, and Herdr 0.9.1 or newer for the optional dashboard. The read-only plugin does not require Python; the executor's flow producer requires Python 3 and POSIX file locking for its bundled ledger command. Preserve existing client versions and authentication.

In local mode, read the target repository's `AGENTS.md`, `CLAUDE.md`, contribution/release policies, Git status and worktree list. Resolve `PRIMARY_REPO` from the first `worktree` entry of `git worktree list --porcelain -z`; verify it is the permanent repository main checkout, not temporary or bare metadata. Stop if that permanent checkout is missing or ambiguous. Preserve existing flow state elsewhere and coordinate migration before writing; never create a second writable flow copy. For a nonstandard metadata layout, confirm the intended private-draft owner with the user rather than guessing from metadata parents; resolve `GIT_COMMON_DIR` with `git rev-parse --path-format=absolute --git-common-dir`. Resolve the target session's actual checkout separately. Do not switch a shared checkout's branch.

In local mode, determine the integration/base branch and merge method from existing repository policy. If either is unresolved, ask the user before rendering those decisions. Global mode records no branch or merge decisions; the rendered workflow takes them from each repository's policy, or asks the user, when the flow runs. Do not assume `develop`, `main`, merge commits, production promotion, deployment or branch cleanup rules. User approval of setup does not authorize any of those operations.

Discover these required skills through the host: `beads`, `wnz-implementation-planner`, `wnz-plan-simplicity-review`, `wnz-plan-reviewer`, `wnz-phase-executor`, `wnz-task-implementer`, `wnz-code-reviewer`, `wnz-ship`, `wnz-dead-code`, `wnz-independent-review`, and their declared dependencies. Resolve installed paths through discovery, not relative sibling directories. WNZ sources live in `wnz99/llm-dev-skills`; Beads lives in `steveyegge/beads`. Use each skill's installation/update instructions. Shared user skills belong under `~/.agents/skills`; preserve existing Claude discovery links. Missing dependencies block the affected workflow; do not silently omit gates. `wnz-ship` owns PR creation and whole-description preparation; setup only checks discovery and never publishes. Repository-specific release-note tooling is optional; use the repository's PR template when no release-note skill is installed.

Resolve `scripts/ledger.py` and `references/ledger-usage.md` inside the discovered `wnz-phase-executor` package. Run `python3 <resolved-script-path> --help` as a side-effect-free prerequisite check, quoting the resolved path for the shell. Confirm it exposes `--context`, `preflight`, `prepare-registration`, `register` and `sync`, and its reference documents schema-2 formal binding and pre-review initialization. A missing script, reference, Python interpreter or POSIX locking support blocks affected execution; update the complete package rather than copying only `SKILL.md`. Check `bd --version` and command help for the verified local embedded route, explicit IDs, JSON show/history, actor attribution, dependency operations, sandbox and guarded `update --if-status`. Do not run initialization, migrations, registration or lifecycle commands during setup. Do not create a ledger, Beads workspace or tickets; no shared/global database or remote calls are needed for these checks.

Re-render existing global or local workflows from the current template only with a compatible complete executor package. Stage and verify them together before activation; retain private backups of touched files and preserve intentional local differences. Finish an in-flight rollout under its original workflow before enabling this pair for future flows. Prior formal plans, ledgers and dashboards remain read-only history without `bd`; do not migrate them or route writes through standalone mode. Standalone executor use still supports explicit reviewed Markdown history import under its own contract. Rollback preserves new formal artifacts and freezes their writes until a compatible pair is restored; it does not disable the schema-1 dashboard reader.

GSD is optional. Check whether each client exposes an installed `gsd-quick` workflow and report the result. Do not install GSD. Without it, the workflow writes its own GSD-shaped tracking record (see **Tracking record** in `WORKFLOW.template.md`); missing GSD never blocks setup or a flow. Setup must not invoke the full quick workflow, which also executes work.

## Render the workflow

Back up each file you will modify with private permissions, outside any repository. Preserve unrelated content and concurrent edits. The workflow directory (`FLOW_DIR`) is the absolute path of `$HOME/.agents/feature-flow/` in global mode and the primary worktree's `.agents/feature-flow/` in local mode; render it without `~`. Create `FLOW_DIR/WORKFLOW.md` by rendering `WORKFLOW.template.md`: replace `{{REPOSITORY_SETTINGS}}` with the block for the chosen mode below, then replace every `{{FLOW_PLUGIN_ROOT}}` with the absolute plugin directory and the block's other `{{...}}` markers with their resolved values. Angle-bracket names such as `<PRIMARY_REPO>` in the global block stay as written; the flow resolves them when it runs. Quote shell commands for the actual shell (for POSIX shells, Python `shlex.join` is suitable). Do not interpolate raw paths into shell commands; cover spaces, apostrophes, dollar signs and backticks. No other unresolved template markers may remain. Keep this as the single workflow body.

Local mode settings block. Render `{{PRIMARY_REPO}}` as the absolute primary worktree path, `{{BASE_BRANCH}}` and `{{MERGE_METHOD}}` as the resolved policy choices, and `{{VALIDATE_COMMAND}}` as one shell-safe command from the argv `["bun", FLOW_PLUGIN_ROOT + "/src/checkFlow.ts", PRIMARY_REPO + "/.planning/drafts"]`:

```markdown
- `PRIMARY_REPO`: `{{PRIMARY_REPO}}`.
- Integration branch fallback: `{{BASE_BRANCH}}`.
- Merge method: `{{MERGE_METHOD}}`.
- Templates directory: `{{PRIMARY_REPO}}/.agents/feature-flow/`.
- Validator: `{{VALIDATE_COMMAND}}`.
- Client loaders: repository-local; see **Linked worktrees and clients**.
```

Global mode settings block. Render `{{FLOW_DIR}}` as the absolute workflow directory. Before rendering, ask the user once for the fallbacks used when a repository's policy names no integration branch or merge method, and render `{{BRANCH_FALLBACK}}` and `{{MERGE_FALLBACK}}` as short phrases, for example `the repository's default branch`, `a merge commit`, or `ask the user and record the answer in DISCOVERY.md`:

```markdown
- `PRIMARY_REPO`: the current repository's permanent main checkout, resolved as **Local flow identity** describes.
- Integration branch: current repository policy; if policy names none, {{BRANCH_FALLBACK}}.
- Merge method: current repository policy; if policy names none, {{MERGE_FALLBACK}}.
- Templates directory: `{{FLOW_DIR}}`.
- Validator: run `bun {{FLOW_PLUGIN_ROOT}}/src/checkFlow.ts <PRIMARY_REPO>/.planning/drafts`, quoting each argument for the active shell.
- Private drafts: before creating the first draft in a repository, add `/.planning/drafts/` to `$(git rev-parse --path-format=absolute --git-common-dir)/info/exclude` unless that path is already ignored or intentionally tracked.
- Client loaders: global; no per-repository or per-worktree loader is needed.
```

Copy `FLOW.example.json`, `PLAN.template.md`, `DISCOVERY.template.md` and `STATE.template.md` to `FLOW_DIR` as reusable templates. Do not create a flow, a draft folder, `FLOW.json`, a feature worktree or GSD task during setup. Real drafts are created only after the user chooses formal planning, under the primary worktree's `.planning/drafts/<flow-id>/`. When creating a real draft, replace the sample's local ID, title and timestamp, and render `{{FLOW_ID}}` and `{{TITLE}}` in the plan/discovery templates. Keep unlinked `linear_id: null`, empty PRs and approvals until actual associations or approvals exist. Never infer approvals from the sample.

The draft-folder limit does not replace `wnz-phase-executor`'s canonical ledger or detailed role reports. Discover that skill's runtime references, including `references/coordinator-templates.md` and `references/coordinator-boundary.md`, through the host. During formal planning, initialize its schema-2 PENDING ledger before review, outside the draft folder in an approved ignored location or external scratch path; do not create it during setup. Registration and amendments retain that ledger and all review/approval history. This exception permits required executor evidence, not arbitrary extra files or duplicate transcripts. Beads owns task status after registration; the helper owns guarded transitions, timing evidence and projection. FLOW.json remains a schema-1 dashboard projection: its author records supported status, steps, tasks, reviews, approvals and evidence pointers only. Never inject canonical gate, dispatch, source-state or role-status fields. The plugin reads this projection without a Beads dependency; executor gates and resume depend on the canonical ledger/reports, never FLOW.json or GSD summaries. Missing canonical artifacts block dependent execution even if the projection reports completion or approval. Records with task titles, task times and `active` steps need this plugin version or newer. Repo-local legacy dashboards and older plugin copies reject them as invalid, so migrate a repository to the shared plugin before re-rendering its workflow. Reopen Flow panes that were open before the update.

## Local mode: private files and loaders

Add root-anchored exclusions to `GIT_COMMON_DIR/info/exclude` for the private files in each client checkout: `/.agents/feature-flow/`, `/CLAUDE.local.md`, and `/.codex/config.toml`. Add `/.planning/drafts/` only if that path is not intentionally tracked already. Do not change tracked ignore policy or hide already tracked files. If any proposed private instruction/config file is tracked, preserve its existing ownership and ask the user which supported local override to use; do not overwrite or silently untrack it.

Merge `claude-loader.template.md` into each relevant checkout's `CLAUDE.local.md`, rendering `{{CLAUDE_IMPORT_PATH}}` as the absolute primary-worktree workflow path, with each space escaped as `\ ` for Claude import syntax. Do not wrap the import in quotes or Markdown code spans. Preserve the actual unescaped workflow path separately for Codex. See [Claude memory imports](https://code.claude.com/docs/en/memory#import-additional-files). Claude loads this private file automatically. Update an existing managed flow block in place; otherwise append exactly one block. Preserve all existing imports and instructions.

Merge the root-level `developer_instructions` from `codex-loader.template.toml` into each relevant checkout's `.codex/config.toml`, preserving existing developer instructions and all tables, comments, hooks, MCP servers, permissions and trust. Render `{{WORKFLOW_FILE}}` to the same absolute path used by Claude. Append a single loader paragraph if the root string already contains other instructions. Do not create duplicate TOML keys or append a root key under an existing table. Encode the loader as a valid TOML string, escaping any embedded quotes/backslashes; parse TOML after editing. Project Codex configuration loads only for trusted projects; report existing trust status and let the user handle any native trust prompt. Setup must not silently grant trust.

Linked worktrees share private draft state through `PRIMARY_REPO`, but their local client files are separate. Install the loaders in the checkout(s) where sessions will run; before future sessions in newly created worktrees, repeat only the local-loader and ignore checks. Do not copy or fork the workflow body. Both clients must read the same primary-worktree path.

## Global mode: instruction trigger

Render `global-loader.template.md` with `{{WORKFLOW_FILE}}` set to the absolute `FLOW_DIR/WORKFLOW.md` path. Merge the result into each client's global instructions file: `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/CLAUDE.md` for Claude Code and `${CODEX_HOME:-$HOME/.codex}/AGENTS.md` for Codex. If `${CODEX_HOME:-$HOME/.codex}/AGENTS.override.md` exists, Codex reads it instead of `AGENTS.md`; merge the block there and report it. If both paths resolve (after following symlinks) to the same file, edit it once. Edit the resolved target path in place; never replace or remove a symlink. If a file does not exist, create it with private permissions containing only the block. Update an existing `herdr-flow-status` managed block in place; otherwise append exactly one block. Preserve all other content. Global mode adds no repository files and no repository-local client configuration.

## Plugin and optional live sources

From `FLOW_PLUGIN_ROOT`, run `bun install --frozen-lockfile`, then `herdr plugin link "$FLOW_PLUGIN_ROOT" --enabled`. The plugin is installed once per Herdr machine, with ID `herdr.flow-status`; it runs against any pane's project directory. Do not install a separate plugin per project or copy its implementation into target repositories.

Local status works without network access or provider credentials. An unlinked flow displays `Linear: not linked`; with no attached PRs, live opening and refresh make no provider calls. Live PR status uses existing `gh` authentication only for explicit PR numbers. Live Linear status uses the standard `LINEAR_API_KEY` from the Herdr server environment only for explicit associations. Load only an approved external mode-600 environment file; do not search for or print credentials, pass them as command arguments or Herdr `--env`, or commit them. For projects with separate Linear accounts, prepare the appropriate server environment explicitly; do not guess a key from another project. A server started before credential loading does not inherit a later shell change. Missing credentials for linked sources remain an unavailable state; do not restart a shared server without coordinating affected sessions.

Open the dashboard only on request. Use live `herdr agent list` to find the unique current session/project/task pane, verify its visible context, then run the following with the verified `PANE`, actual `PROJECT_CWD`, and current Herdr CLI contract:

```sh
herdr plugin pane open --plugin herdr.flow-status --entrypoint flow \
  --placement split --direction right --target-pane "$PANE" \
  --cwd "$PROJECT_CWD" --env HERDR_FLOW_STATUS_OFFLINE=1 --focus
```

Verify the returned plugin pane shows the expected branch and flows. The offline flag is non-secret and prevents remote calls. Omit it for approved live status. The dashboard only reads state; it never writes flow records, GSD, issues or PRs.

## Verification and handoff

Run `bun "$FLOW_PLUGIN_ROOT/src/checkFlow.ts" <temporary-drafts-directory>` against a temporary flow directory containing the bundled example. Delete the temporary fixture afterward. Do not run the example as a real task. Search rendered files for unresolved `{{...}}` markers and for stale project names/paths. In local mode, parse Codex TOML with a TOML parser, resolve the Claude import and Codex loader to the exact same workflow, verify each private file with `git check-ignore`, and confirm `git ls-files` does not list it; a tracked file is not made private by an ignore rule. In global mode, confirm each client's global instructions file contains exactly one `herdr-flow-status` block naming the same existing workflow path, and that symlinked instruction files are still symlinks.

Check the required skills in both client discovery contexts. Report whether each client exposes `gsd-quick`; either result is valid. Report missing dependencies, untrusted project configuration, unavailable live credentials and checks not run separately. Do not claim agent-loaded instructions solely because a file exists: new sessions must load the private instructions; existing sessions need a restart or the client's documented reload process. Do not launch billable agent sessions solely to test an installation without task authorization.

Report exact installed paths, resolved policies, files changed, verification evidence and the next step. The next step is discussion or an explicitly chosen plan, never automatic execution. Roll back only the managed flow edits after comparing backups for unrelated changes: in global mode, remove the `herdr-flow-status` blocks, any instruction file this setup created, and `~/.agents/feature-flow/`; remove a plugin registration only if this setup created it and no other repo uses it.

Client integration contracts: [Claude local instructions and imports](https://code.claude.com/docs/en/memory) and [Codex configuration precedence](https://learn.chatgpt.com/docs/config-file/config-basic).
