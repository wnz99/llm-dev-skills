# Personal feature workflow

Default preference, not mandatory: follow the user's chosen alternative, including full GSD, when explicitly requested. Canonical personal workflow for Claude and Codex. Claude and Codex load this shared file; keep the workflow here only. Repository policies and explicit user instructions take precedence.

Conversation before workflow:

- Start with a normal conversation about the task. Answer questions, explore options and tradeoffs, and clarify intent using the existing context. Read-only investigation is allowed when useful; do not turn the discussion into a formal intake or checklist.
- A task idea, ticket mention, or exploratory question does not by itself start the feature workflow. During discussion, do not create PLAN.md, DISCOVERY.md, FLOW.json or GSD records, create a feature worktree, or dispatch planning/review agents.
- Start formal planning when the user explicitly asks for a plan or a named workflow. Otherwise, when the context sufficiently establishes the problem, desired outcome, scope and material constraints, briefly summarize your understanding and ask whether the user wants to formalize it into a plan. Wait for agreement before starting; enough context alone is not approval. Do not repeatedly offer planning while the user is still exploring.
- Reuse decisions and context already discussed once planning starts; do not restart discovery or ask answered questions. Approval to prepare a plan is separate from approval to implement it.
- Small, clear, directly requested edits may be completed without the feature workflow. Respect an explicitly chosen alternative and resume an already approved workflow without asking to start it again.

## Repository settings

{{REPOSITORY_SETTINGS}}

## Local flow identity

A flow needs no Linear issue or remote ticket service. New formal flows require local Beads task tickets as **Beads planning and registration** describes. Choose a stable local flow ID such as `cache-cleanup`. Schema 1 keeps the historical `ticket` key for that required ID; normally use the same ID as the draft directory name. Omit `linear_id` or set it to `null` when unlinked, and use `prs: []` until a PR is attached. Never infer a Linear association from the local ID, folder, title or branch. Existing linked records keep their explicit associations. Create a real draft from the `PLAN.template.md`, `DISCOVERY.template.md` and `FLOW.example.json` files in the templates directory from **Repository settings**; render the heading markers with the local flow ID and title, and replace the example's ID, title and timestamp.

The canonical private draft root is the permanent repository main checkout's `.planning/drafts/`, shared by linked worktrees. Find that checkout with `git worktree list`; verify it is a permanent checkout, not bare metadata or a temporary worktree. Do not create a second writable flow in a temporary worktree. On another machine, use its permanent repository checkout and adapt the local absolute dashboard/validator paths in **Repository settings**. Shared schema and validator tools remain external user tooling. Preserve existing flow state elsewhere and coordinate migration with its owner before writing; never create a second writable copy. Stop if the permanent checkout is missing or ambiguous.

The workflow below applies after the user chooses formal planning:

- Discover named WNZ skills and required dependencies through the host; stop affected work if missing. Skills own role/model policies and their task algorithms; this user flow owns cross-skill sequencing and the PR review loop.
- Give reviewers requirements and FLOW.json `simplicity` decisions as unbiased evidence. Prefer correct removal or reuse; unresolved requirement conflicts need the user's decision.
- Require host-discovered `wnz-independent-review` before every substantive review or audit, including content, design, simplicity and final validations. Apply its fresh native non-inheriting routing contract; pass bounded requirements, accepted decisions/rules and artifact/evidence pointers, never author reasoning or conversation history. An already qualified reviewer applies helpers within its assignment without recursion. Keep isolation evidence in existing canonical reports/metadata pointers. If prerequisites fail, preserve current phase/cycle and report the blocker, next action and evidence; fabricate no completed review or semantic round reset. Author safety checks and operational inventory remain self-checks, never independent approval.
- Each flow's private dashboard projection lives in `PRIMARY_REPO/.planning/drafts/<flow-id>/FLOW.json` (untracked; schema: `{{FLOW_PLUGIN_ROOT}}/src/flowCore.ts`). Keep only `PLAN.md`, `DISCOVERY.md` and `FLOW.json` there (extra files only when condensing would lose decisions; list them in `DISCOVERY.md`). The coordinator writes supported review summaries, approvals, simplicity removals and resume notes into FLOW.json; the executor ledger command projects task status. Use existing evidence strings for authoritative artifact pointers. After each coordinator write set `updated_at`, `step`, the step's `steps[n]` evidence, and run the validator from **Repository settings**.
- FLOW.json carries static dashboard timing and titles; never invent either. When `step` moves to a step, write `steps[n] = {state: "active", evidence, started_at}`. When the step ends, set its final state and `completed_at`. Moving back to an earlier step: mark a step done only if it really finished; remove an unfinished step's record. Re-entering a step keeps its first `started_at` and removes `completed_at`. Resolve `references/ledger-usage.md` and `scripts/ledger.py` through the host-discovered `wnz-phase-executor` package. Read that reference before ledger initialization, registration or lifecycle work. Beads owns current task status; the helper owns guarded transitions, timing evidence and projection to FLOW.json. Use its formal lifecycle commands with `--ledger LEDGER --context DRAFT` at dispatch, accepted completion and accepted invalidation, then `sync` for recovery. Workers return evidence; only the coordinator writes task lifecycle state. Do not maintain a second task-status map. Serialize coordinator FLOW.json writes with `FLOW.json.lock`; preserve `Beads task status is stale; run ledger sync.` as the first nonblank `next` line until verified helper projection clears it. Times are ISO-8601 with offset and no later than `updated_at`. Elapsed is wall-clock time, including reviews, retries and pauses. Keep phase timing under the separate rules below. Run the existing full schema validator after writes and fix every validation error; helper consistency checks do not replace it. If the plugin cannot accept the helper's supported task fields, report the outdated plugin and preserve the canonical ledger while projection repair remains pending.
- Record timing for every phase, including planning, reviews, annotation, approval waits, registration and finalization; task timing does not replace phase timing. Persist the phase's real start before doing its work or waiting for approval, then persist its finish before advancing. Premerge GSD summary preparation belongs to phase 11; phase 13 starts only after merge and any required phase 12 work, for final GSD reconciliation and completion verification. Never mark phases 11 and 13 active together. For a skipped or n/a phase, record that decision and its `completed_at`; do not invent a start. On resume, preserve known timestamps and recover missing ones only from authoritative timestamped evidence. Leave unavailable historical times absent and report the gap; never use the resume time, file modification time or `updated_at` as a substitute.
- `wnz-phase-executor` owns the authoritative execution ledger and detailed role reports. Resolve its runtime references, including `references/coordinator-templates.md` and `references/coordinator-boundary.md`, through the host-discovered skill. Keep that one ledger and its reports in an approved ignored location or external scratch path under executor rules, outside the draft folder; this exception permits required executor evidence, not arbitrary extra files or duplicate transcripts. Never add unsupported gate, dispatch, source-state or role-status fields to schema 1. FLOW.json and GSD summarize supported state and point to canonical evidence; neither can approve an executor gate. On resume recover the canonical ledger and required reports first; missing artifacts block dependent execution even when FLOW.json says done or approved.
- GSD is the shared, tracked record, written by installed GSD tooling or by the **Tracking record** fallback; write through to it only at milestones: step 8 first resolves the integration branch from current repository policy, falling back to the integration branch from **Repository settings** when policy does not specify one. Stop if neither supplies a decision; resolve the branch with the user before creating the feature worktree. Then create the flow's feature branch from the resolved integration branch (or resume that feature branch) in its own worktree, never the shared main checkout, add it to FLOW.json `branches`, then register GSD as step 8 specifies, creating the quick folder (decisions + short discovery summary + the verbatim approved plan, in `gsd-quick`'s own file names); gsd-quick does not add the `Registered Work` row, so add it to .planning/STATE.md yourself; set FLOW.json `gsd_quick`. Steps 9 and 11 update the quick folder's state/summary file and that row's status with task, review and PR progress. Prepare the step 13 content during phase 11 and include it in the final PR update. Write the quick SUMMARY and move the row to `Quick Tasks Completed` with the PR number when the evidence supports that status. Record any work that must wait until after merge as pending. Mark step 13 complete after the merge and all required work. Batch subsequent GSD results in the follow-up publication described in step 13. Never copy FLOW.json itself into GSD, and name draft paths there as plain text, never Markdown links.

Use the installed planner's compact plan contract: canonical requirement and
contract IDs, human-reviewable outcome/design/safeguards and bounded tasks.
Reuse DISCOVERY/reports for evidence; leave routine exact tests, commands and
private implementation details to the existing implementer near dispatch.
Resolve design-invalidating unknowns before approval. Keep simplicity and
correctness as separate fresh passes. Follow-ups carry delta, impacted IDs and
unresolved findings with qualified unchanged evidence; preserve existing gates,
caps and latest-revision approval binding. No new prep agent, gate or schema.

For every planner dispatch, provide the verified target checkout and known policy
pointers. Require the planner to scan the root and affected nested `AGENTS.md`
files, applicable host instructions, linked guidance, and repository and component
documentation folders before drafting or revising. Before advancing to review,
check that the plan cites applicable sources and shows where material rules affect
decisions, tasks, or acceptance. If the scan finds no applicable policy, require
the plan to record the locations searched. Recheck when affected paths change.
If material policy uncertainty remains after the scan, keep dependent drafting
blocked and use `wnz-grill-me` through the existing clarification path. Start with
the first unresolved policy question unless the user has declined the interview.
Record confirmed answers in the existing discovery notes and pass them to a fresh
planner.

1. Carry the conversation into planning and confirm any unresolved scope before implementation. Record the original user requirements in `DISCOVERY.md` before drafting. Record later scope decisions separately so the original requirements remain available for comparison.
2. Resolve the Beads binding and initialize the canonical schema-2 ledger with a `PENDING` plan gate as **Beads planning and registration** describes, before planner self-review or independent review. Prepare the plan in a fresh `wnz-implementation-planner` sub-agent, including its pre-draft clarity check, template and self-review, without implementation. Give it the binding and ID reservation rule; every independently verifiable task needs a stable `unit_id` and literal `beads_id` before review. If it returns `CLARIFICATION_REQUIRED`, follow the executor's pre-plan clarification path: use `wnz-grill-me` for policy uncertainty as above and offer it for other material gaps, collect confirmed decisions in existing records, then dispatch a fresh planner with bounded answers. Keep dependent drafting blocked until material gaps are resolved; add no phase or dashboard schema. Defer the independent plan gate to step 4 after the simplicity pass.
3. Run `wnz-plan-simplicity-review` on the whole plan under shared independent routing (fresh non-inheriting native sub-agent). The reviewer remains read-only and returns justified proposals in its assigned report. A fresh `wnz-implementation-planner` applies accepted corrections to the plan; the coordinator projects actual decisions, removals and their reasons into existing FLOW.json `simplicity` and evidence fields. Keep the independent plan gate in step 4.
4. Apply `wnz-phase-executor`'s `references/independent-plan-review.md` gate with a fresh, read-only `wnz-plan-reviewer`. Use `wnz-implementation-planner` for corrections. Follow the gate's cycles, two-round cap and annotation rules; record verdict and evidence for the latest semantic revision in FLOW.json `reviews`.
5. If review changes add anything material, re-run the read-only simplicity review on those changes only, using another fresh isolated reviewer. Apply justified corrections through a fresh planner and project actual decisions as in step 3; preserve the existing plan gate and review-cycle limits.
6. Offer Plannotator annotation when the plan is ready; open it on request and incorporate the feedback (feedback starts a new review cycle).
7. Follow **Plan approval request**, then wait for user approval of the latest plan, its task IDs and decision points before implementation. Persist the matching review/gate tuple and separate user execution authorization in the original canonical ledger; record the approval summary in `approvals.plan`.
8. Register the approved task graph in Beads through **Beads planning and registration**, retaining that ledger and its gate history. Only after full registration succeeds, copy the approved plan using the installed `gsd-quick` initialization and artifact conventions for tracking. Read that client's workflow and stop before planner/executor dispatch; a full quick invocation also executes work. Without installed GSD, write the **Tracking record** fallback instead. Preserve approved tasks and decisions without replanning. Record the quick path in `gsd_quick`.
9. Execute with `wnz-phase-executor`; it owns `wnz-task-implementer` dispatch, verification, independent `wnz-code-reviewer` task reviews and fix loops. Do not add duplicate gates. Keep detailed execution and review evidence in its canonical ledger/reports; project supported summaries and evidence pointers into FLOW.json.
10. Content (banks, reference answers, fixtures): model draft, fresh isolated native independent content review through shared routing, user approval, then freeze; record the approval in `approvals.content`.
11. Apply **Commits and CI/CD** before preparing the first PR publication. Then apply host-discovered `wnz-ship` to prepare/create the PR with required release notes before the executor's final aggregate review. Stop shipping if that dependency is missing; obtain it from its matching directory in `wnz99/llm-dev-skills` through the host installer or manual installation. Use its template, language policy, commands and publication verification instead of a local creation procedure. Record the returned verified PR in `prs`, then follow the **PR review loop** below. After its merge gate passes, merge using the merge method from **Repository settings**. After the merge record the merge sha in FLOW.json `steps["11"].evidence` only. Keep the flow active while required verification, explicitly authorized live runs or GSD result updates remain.
12. Paid or live runs only with explicit user approval.
13. Update GSD context, summary and state with execution results and verification evidence. Complete the **Flow storage cleanup** below before marking FLOW.json `status: done` and `step: 13`, and only after the merge and all required work are verified complete. If required runs happen after merge, record pending work honestly in the premerge summary; publish later GSD results through the repository-approved follow-up branch/PR process using `wnz-ship` for PR creation, not direct writes to a shared integration checkout.

## Plan approval request

Use this format for initial and amended plan approval requests. Identify the
latest reviewed revision and link to it. Keep the request brief and use the
sections below in order.

- **Key points**. Summarize the outcome and decisions that need approval in a
  few short bullets. Keep supporting detail in the linked plan.
- **Changes to original requirements**. Compare the plan with the original
  requirements in `DISCOVERY.md`. Include all material differences, including
  those agreed during discovery or review. If the original scope is unclear,
  resolve it with the user before asking for approval.

Use one short bullet per affected requirement. Start with **Added**, **Changed**,
**Removed** or **Deferred**, followed by the requirement name and its ID when
available. State the original and proposed behavior where applicable, plus why
it changed and what the user will notice or need to decide. Use two short
sentences if needed. Use the example below as a pattern.

- **Changed — CSV export (R3).** The request covered all records. The plan
  exports filtered results to match the current view.

If there are no material differences, write `- None.` under that heading.
End the request with an explicit ask to approve the linked revision.

## Beads planning and registration

Before new formal planning, discover `beads` and the compatible complete
`wnz-phase-executor` package through the host. Obtain missing skills from their
canonical sources (`https://github.com/steveyegge/beads` and
`https://github.com/wnz99/llm-dev-skills`) through the host installer or manual
installation when authorized. Missing skill, `bd`, Python or compatible helper
blocks affected planning/execution; report the dependency without creating
storage. Side-effect-free preflight checks CLI version/help for explicit IDs,
JSON show/history, actor attribution, guarded `update --if-status`, dependencies,
sandbox and embedded initialization. Read the executor's ledger reference for
the verified CLI route and its safety checks. Setup never provisions storage.

Resolve one canonical workspace from the verified permanent checkout, never
from a linked worktree's path or ambient Beads context. Reuse an existing
project workspace only when its storage and visibility are authorized for this
flow and `python3 SCRIPT preflight WORKSPACE` passes before you record the
binding. Resolve `SCRIPT` from the installed executor package. Otherwise choose
private local storage outside tracked files: let `project_key` be the first
16 lowercase hexadecimal characters of SHA-256 of the canonical checkout's
UTF-8 absolute path. Use `<state-root>/feature-flow/beads/<project_key>` with
prefix `ff` plus the first eight characters of `project_key`. `state-root` is
the canonical absolute `XDG_STATE_HOME` when set, otherwise `$HOME/.local/state`.
Record this choice once; resumes and linked worktrees reuse it even if their
environment changes. Do not create an absent workspace yet.

Record exactly one fenced JSON execution object in DISCOVERY.md, using the
ledger reference's shape: `mode: "beads"`, `flow_id`, canonical `checkout`,
`workspace`, `prefix` and external/ignored `ledger_path`. Initialize that ledger
with `--ledger LEDGER --context DRAFT init --seed SEED`, a `PENDING` gate and
optionally empty tasks before review. This calls no Beads command. The planner
then reserves `<prefix>-<task_key>` for each task, where `task_key` is the first
16 lowercase hexadecimal characters of SHA-256 of UTF-8 `flow_id`, one NUL byte,
then stable `unit_id`. Put the literal ID beside its unit in PLAN.md. Check
uniqueness; retain IDs for unchanged identities across revisions. Approval
binds these literal IDs. Each ledger task copies the approved title,
description (deliverable, ownership, constraints), acceptance and dependency
unit IDs; schema 2 has no persistent task `status`.

Keep all reviews, gate tuples, approvals and reports in the same canonical
ledger before workspace/ticket creation. After step 7, run
`--ledger LEDGER --context DRAFT prepare-registration --evidence APPROVAL_REF`.
Only then provision absent storage in its actual directory with private
permissions. In a newly created private workspace, run `git init` there first:
the verified Beads context reader needs that workspace's own Git root. Do not
initialize or reconfigure an existing user workspace or the source checkout.
Then use the explicit prefix and `bd --sandbox init --skip-agents --skip-hooks
--non-interactive --prefix PREFIX`. Beads creates its generated Git files and
local role setting inside that new private workspace; keep them confined there.
Use the ledger reference's pinned local
environment for every coordinator `bd` call, including command-scoped backup,
export and remote-sync isolation. Run `python3 SCRIPT preflight WORKSPACE`
before writing tickets or edges to verify the same isolated route. Leave
persistent Beads settings, client configuration, hooks, tracked policy and
remotes as configured. Keep coordinator calls on local storage.

Use normal coordinator CLI commands, not another registration service. Check
each reserved ID with `show --json` first. Create only missing approved IDs with
`create --id ID --title TITLE --description DESCRIPTION --acceptance ACCEPTANCE
--metadata JSON`; metadata contains immutable
`executor_identity: {"flow_id":"FLOW_ID","unit_id":"UNIT_ID"}`. Read each
issue back and compare identity and full approved contents. A retry reuses a
matching issue; collisions or unexplained drift block registration. Wire
`dep add DEPENDENT_ID PREREQUISITE_ID`; verify blocking edges from `show`,
whose acceptance field is `acceptance_criteria`. After the entire approved
active graph agrees, run `--ledger LEDGER --context DRAFT register --evidence
READBACK_REF`. Only its successful read-back permits dispatch, fresh task
projection or copying that revision to GSD.

For an approved amendment, preserve the ledger, task identities and history.
Record the new review/approval tuple, then prepare that revision before replacing
its graph or changing tickets. Reconcile only approved additions, edits and
dependency changes; remove superseded flow-owned edges. Keep removed tasks
with `retired: true`, their IDs and evidence; close their tickets as retired,
not as accepted implementation. Exclude them from active dispatch/projection.
Read back the complete graph and register the new revision before resuming.
On interruption, recover the same ledger and pending revision, inspect existing
issues and apply only outstanding approved changes. Never reset gates or
create replacement tickets/ledgers. Preparing a newer approved revision may
replace an interrupted pending revision while retaining its history.

## Historical access and cutover

Previous plans, ledgers and FLOW.json records remain read-only history without
Beads. Read them directly, use helper `check` for metadata inspection, and use
the unchanged dashboard/validator offline. No Beads loader or reader dependency
is needed. Historical formal flows without a binding cannot be mutated or
migrated by this workflow; do not bypass this rule by omitting `--context` or
using standalone commands. A new formal flow with missing/mismatched binding
also blocks writes. Schema-1 standalone executor use, explicit reviewed history
import and optional `--flow` projection remain supported under the executor's
standalone contract. Finish an in-flight rollout under its original tooling
before enabling the new workflow and compatible writer for future flows.
Rollback preserves new artifacts and freezes affected formal writes until a
compatible workflow/helper is restored; the schema-1 read path stays available.

## Flow storage cleanup

The flow coordinator owns cleanup of the flow's temporary resources, including artifacts outside the repository. External execution roots such as `~/.local/state/<project>/flows/<flow-id>/` are not permanent storage for every test run.

- At setup, record the exact artifact roots and owned runtime resources in the existing discovery record or execution ledger. Distinguish disposable outputs from authoritative evidence and resources shared with other flows. Do not add dashboard schema fields or create a second ledger.
- After final verification and before marking a flow done, stop its owned processes and remove disposable build outputs, coverage reports, dependency copies, test databases, APKs, duplicate captures, logs and runtime fixtures. Remove flow-owned emulator snapshots or devices only after confirming that they are stopped and no other flow needs them. Preserve uncommitted source work, user data and shared resources.
- Retain the compact canonical plan, ledger, review and verification reports, decisions, PR references and final summary needed to explain the result or resume follow-up work. Preserve unique evidence still required by those records. Before removing bulky evidence, retain its essential findings, commands, results and limitations in the canonical report; update references to identify removed artifacts honestly. Never imply that a deleted artifact remains available or turn a failed run into a successful one.
- At flow start or resume, inspect the sizes of the project's known external flow roots for stale data. Match each candidate to its authoritative flow state and check ownership, outstanding work and live processes. Age or an old folder name alone does not prove that data is disposable. Do not prune active, paused, blocked or unidentified flows; confirm cancellation before treating abandoned work as finished. For completed flows, apply the same cleanup rules to leftover disposable artifacts. Obtain scoped deletion authorization if existing user instructions do not already cover that cleanup.
- Use exact validated paths and the host's coordination rules before deletion. Do not recursively sweep unrelated application containers or request broader macOS permissions for housekeeping. Verify the removals, measure available disk space before and after, and record the removed paths, retained evidence, reclaimed space and any deferred cleanup in the existing final summary. Report cleanup failures explicitly rather than claiming completion.

## Tracking record

GSD is optional. At step 8, check whether this client exposes an installed `gsd-quick` workflow. If it does, use it as step 8 describes. If it does not, do not install GSD and do not block. Before writing the fallback, choose where the record goes:

1. If the integration branch already tracks `.planning/STATE.md` or `.planning/quick/`, and `.planning/` is not ignored or excluded by repository policy, write the tracked record.
2. Otherwise, if an earlier flow's `DISCOVERY.md` in this repository records a tracking-record choice, reuse it.
3. Otherwise, ask the user once: write the tracked record (default), keep a private record in a `## Tracking record` section of the flow's `DISCOVERY.md`, or skip it.

Record the choice in `DISCOVERY.md`. A private record holds the registration, progress and summary at the same milestones; a private or skipped record keeps FLOW.json `gsd_quick: null`, makes no tracked commits, and step 13 updates only `DISCOVERY.md` (or nothing, for skip). For a tracked record, write the same record shape yourself, in the feature worktree, at the same milestones and under the same commit rules. Elsewhere in this workflow, "GSD" means this record, whichever writer produced it.

- ID: `<YYMMDD>-<xxx>`, the local date plus 3 random lowercase letters or digits, unique among `.planning/quick/` folders. Slug: the flow title in lowercase kebab case, at most 40 characters.
- Step 8: create `.planning/quick/<id>-<slug>/` with `<id>-CONTEXT.md` (a `## Registration` note stating that no GSD tooling wrote the record, the draft path as plain text, then decisions and a short discovery summary) and `<id>-PLAN.md` (the approved plan, verbatim). If `.planning/STATE.md` is missing, create it from `STATE.template.md` in the templates directory, with its date marker set to today's date; otherwise preserve its content and add any missing table. Add a `Registered Work` row: `| <id> | <title> | Registered | [<id>-<slug>](./quick/<id>-<slug>/) |`; when the table already exists with other columns, follow its columns and heading level instead, and set FLOW.json `gsd_quick` to the folder path.
- Steps 9 and 11: update that row's status and the `Last activity` line with task, review and PR progress.
- Step 13 content: write `<id>-SUMMARY.md` with results, verification evidence, the PR number and any pending work, then move the row to `Quick Tasks Completed`, putting the PR number in a matching column or in the status.
- Never claim GSD validation for a fallback record. If GSD becomes available later, keep updating an existing fallback record through this fallback at the remaining milestones; do not convert, re-register or validate it with GSD tooling. If GSD wrote an existing record and is unavailable now, keep that record's file names and columns when updating it.

## Commits and CI/CD

Keep intermediate implementation, review fixes and tracking updates in the feature worktree. Use the existing ledger for checkpoints. Commit a coherent batch at publication, or sooner when repository policy, an integration handoff or a concrete recovery need requires a commit. Tell workers which boundary applies. Keep changes separate where required for review, integration or rollback.

Before publishing, check which events trigger CI or deployment. Run focused local checks on the batch and publish the ready revision once. Combine the pending code, release-note and tracked GSD changes that belong in that update. Repository requirements, requested checkpoints and checks that can only run remotely may require earlier publication. Apply existing authorization for commits, pushes and deployment. Use ordinary pushes and preserve published history.

Check existing runs for the intended revision before triggering a job. Wait for in-flight required checks and reuse valid results from that revision. Diagnose failures before retrying. When the evidence supports a transient failure, rerun only the failed jobs for the same revision where supported. For a product failure, batch the fixes and verify locally before pushing again. Follow required CI, deployment and merge policies.

## PR review loop

This user flow owns the PR loop and its dashboard projection. The coordinator uses the executor's existing dispatch, fix and verification machinery; `wnz-code-reviewer` performs one assigned review pass at a time. Do not start a nested skill-owned loop or add a second final-review gate. One fresh full-branch/PR review satisfies both the executor's final aggregate review and the initial PR review.

1. Start phase 11 before preparing the PR and record its real `started_at`. Before each review dispatch, put a concise first line in FLOW.json `next`, such as `PR review R1: reviewing the full branch`. Dispatch a fresh read-only `wnz-code-reviewer` over the full candidate from the original branch merge base, including local review fixes and relevant consumers. Bind the report to the candidate commit and scoped dirty/untracked snapshot using the executor ledger. Point to that evidence in phase 11. When the PR shows an older revision, identify both revisions for the reviewer.
2. After each returned pass, append its actual result to `reviews` with `kind: "pr"`, cycle, round, verdict, reviewer model and findings. A shared aggregate/PR pass gets one entry, not duplicate `final` and `pr` entries. Use `CLEAN` for a complete pass with no findings and `FINDINGS` for a complete pass with findings. Schema 1 accepts High, Medium and Low; project a Nit as Low with its original Nit label in the summary, keeping the full report authoritative. An incomplete or unavailable review blocks progress; report it in `next` and evidence without fabricating a completed pass. Preserve existing review history and advance round numbers within the current PR cycle.
3. For unresolved High/Medium findings or requirement gaps, set `next` to `PR review R1: fixing findings` with the actual round and remaining counts, then dispatch authorized fixes through the executor. Batch the fixes and verify them locally. Update `next` for verification and the next review, then repeat with a fresh reviewer over the full local candidate. Apply **Commits and CI/CD** before any intermediate publication. A pushed fix, passing tests, or the author's claim does not close the loop. The two-round plan-review cap does not limit this code-review loop; stop only for convergence, a real blocker, or explicit user direction.
4. The merge gate requires a complete independent code review, no requirement gaps or unresolved High/Medium findings, and green required CI on the current head. Record any accepted Low/Nit residuals. Once the local review converges, include pending tracked GSD updates in the candidate before publishing. Reuse a passed review of unchanged scope and state. If a later delta contains only GSD tracking or flow documentation and reviewed executable code, configuration and tests remain unchanged, dispatch a fresh isolated native reviewer through shared routing to validate changed documentation, references and status consistency without another independent code-review cycle. Record the prior reviewed commit, current head, inspected delta and code-equivalence evidence, and reused review/test receipts; do not claim the new head itself was reviewed. Functional code, configuration or test changes require affected fresh verification and review. Material behavior, security or authorization changes do not qualify merely because they appear in Markdown; retain material semantic plan-review gates, initial code review and required CI/merge checks. Commit and push any pending verified changes together to the same PR. Confirm that the published commit matches the reviewed candidate, including any separately validated documentation delta. Set `next` to `PR review R2: passed; checking CI` or the actual next action. Wait for required CI on that published head.

5. Keep phase 11 active until the merge finishes; only then record its `completed_at`. FLOW.json reports these facts and never substitutes for the executor's canonical evidence.

## Linked worktrees and clients

Resolve the primary worktree with `git worktree list --porcelain`; verify the permanent main checkout rather than assuming the first entry is usable. Stop for missing or ambiguous ownership. Private drafts stay there; tracked implementation and GSD milestones belong to the feature worktree. In local install mode, before starting a new agent session in a linked worktree, install the same private Claude import and Codex loader there, pointing to the primary worktree's shared workflow. Preserve existing client settings, permissions and trust. Do not silently mark projects trusted.

## Shared dashboard

Use the single `herdr.flow-status` plugin from `{{FLOW_PLUGIN_ROOT}}`. It reads `.planning/drafts/<flow-id>/FLOW.json` in the primary worktree and uses the pane's current repository/branch. It is read-only. Open only on request, after resolving and verifying the destination pane from live Herdr state. Never reuse a stale pane ID. Use offline mode for a smoke check. Unassociated flows show `Linear: not linked`; with no attached PRs, live opening and refresh make no provider calls. Missing credentials for linked sources and GitHub checks remain unavailable/none, never success. Optional live Linear reads use `LINEAR_API_KEY` from the Herdr server environment; credentials belong in an approved external mode-600 environment file, never in this workflow, Git or plugin arguments.
