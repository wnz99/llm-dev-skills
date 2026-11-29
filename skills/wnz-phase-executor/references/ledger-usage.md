# Execution ledger command

Read this reference before initializing or migrating the canonical ledger,
changing task lifecycle metadata, or repairing its dashboard projection.
The coordinator owns these operations. The command checks formal registration
and the current plan gate, but does not approve gates, inspect source state or
replace required role evidence. Standalone use retains schema 1. New formal
feature flows use schema 2 and read task status from Beads.

## Resolve the package

Resolve `scripts/ledger.py` inside the host-discovered `wnz-phase-executor`
package. It requires Python 3 and POSIX file locking, with no third-party
dependencies. Use absolute paths for the command and artifacts. In the examples,
`SCRIPT` means that resolved script path and `LEDGER` means the approved ignored
or external canonical JSON path.

## Initialize a new formal flow before review

Pass `--context` before the subcommand. It names the canonical draft directory
in the permanent Git checkout, containing `DISCOVERY.md` and `PLAN.md`.
`--flow` supplies an optional standalone dashboard projection; it does not
identify a formal flow. Formal initialization always binds the draft's
`FLOW.json`; an explicit `--flow` must match that canonical path.

Record exactly one fenced JSON object with an `execution` key in `DISCOVERY.md`:

```json
{
  "execution": {
    "mode": "beads",
    "flow_id": "cache-cleanup",
    "checkout": "/absolute/permanent/checkout",
    "workspace": "/absolute/private/project-beads",
    "prefix": "project",
    "ledger_path": "/absolute/private/ledger.json"
  }
}
```

Resolve every path canonically, including symlinks in parent directories. The
draft must be `checkout/.planning/drafts/flow_id`. Linked worktrees reuse this
binding. The workspace is the directory containing `.beads`; it may be absent
while planning. A dashboard alone remains a supported standalone projection.
The command also recognizes formal association from ledger markers, adjacent
draft artifacts, absolute plan references, and canonical ledger pointers in
discoverable drafts. Omitting `--context` does not unlock a known formal ledger.

Initialize the same canonical ledger before planner self-review or independent
review, with a `PENDING` gate. No Beads call or workspace creation occurs here.
The initial task array may be empty. Once the plan reserves IDs, each task has
`unit_id`, `beads_id`, verbatim `title`, `description`, `acceptance`, and a
`dependencies` array of active unit IDs. The description includes deliverable,
ownership and constraints; acceptance contains the observable verification.
Keep nullable `started_at`, `completed_at` and `accepted_state_ref`, report
pointers and optional `dashboard_id`. Omit task `status` entirely in schema 2.

```sh
python3 SCRIPT --ledger LEDGER --context DRAFT init --seed /absolute/reviewed-seed.json --flow /absolute/DRAFT/FLOW.json
```

Schema 2 retains gate tuples, approval, dispatches, timing and reports in this
one ledger. Metadata edits follow existing coordinator rules and take its
`.lock` before atomically replacing it. Preserve command-owned history,
pending operations and accepted-close evidence. A revised gate does not erase
earlier review history. Never initialize a replacement ledger for registration.

## Register an approved revision

Resolve the required `beads` skill through host discovery before coordinator
ticket or dependency writes. Obtain it from `https://github.com/steveyegge/beads`
through the host installer or manual installation if missing; stop registration
until it is available. The runtime requires the `bd` CLI. Its verified route is
Beads 1.3.4 with local embedded Dolt storage. Other routes fail closed until
their correlation behavior is established. Initialize absent storage only after
approval, in its actual workspace directory, with `--sandbox`, an explicit
prefix, `--skip-agents`, `--skip-hooks` and `--non-interactive`. Do not use
`-C` to initialize an absent workspace. Do not configure clients, remotes or
global storage. Test an existing authorized workspace before recording its
binding. Repeat the check after provisioning a new workspace and before
coordinator ticket or dependency writes.

```sh
python3 SCRIPT preflight /absolute/BEADS_WORKSPACE
```

Preflight takes no ledger or draft. It checks the pinned context and the
effective settings of an isolated write invocation using read-only CLI
commands. An existing workspace can keep its backup, export and sync settings.
For each coordinator registration write, use the pinned environment described
below, including its three command-scoped overrides. Run `bd` from the
canonical workspace with `--sandbox --json --dolt-auto-commit on`. Inherit
only `PATH`, `HOME`, `USER` and `SYSTEMROOT` when present. Set
`BEADS_DIR` to the workspace's `.beads` directory. Set `XDG_CONFIG_HOME`,
`XDG_DATA_HOME` and `XDG_STATE_HOME` to its `runtime/config`, `runtime/data`
and `runtime/state` directories, respectively. Set `BD_NON_INTERACTIVE`,
`BD_DISABLE_METRICS` and `DOLT_METRICS_DISABLED` to `1`.

The current gate must be `APPROVED`, with an `APPROVED` `plan_review` matching
`semantic_revision`, `cycle_id` and round 1 or 2. Keep separate nonempty
`execution_authorization` evidence for user approval and execution scope.
These checks do not turn a reviewer verdict into user permission.

```sh
python3 SCRIPT --ledger LEDGER --context DRAFT prepare-registration --evidence /absolute/approved-revision.md
# Coordinator creates or reconciles the approved tickets and edges using bd.
python3 SCRIPT --ledger LEDGER --context DRAFT register --evidence /absolute/registration-readback.md
```

`prepare-registration` persists the reserved stale notice before external
registration or amendment writes and marks registration pending. For an
amendment, do this before replacing the approved task graph or changing tickets.
If registration was interrupted and a newer revision is approved, prepare that
revision in the same ledger. This replaces the pending revision and preserves
the earlier preparation history. Repeating preparation for the same revision
does not append another event.

Preserve removed tasks in the ledger with `retired: true`, their original ID,
timing, evidence and history. Close their tickets so they are non-actionable.
Remove superseded flow-owned edges and reconcile the entire approved graph.
Each active ticket must match its approved title, description, acceptance and
blocking edges. Beads exposes acceptance as `acceptance_criteria`; ledger tasks
retain the `acceptance` key. Set immutable issue metadata
`executor_identity` to `{"flow_id":"cache-cleanup","unit_id":"T1"}`;
the helper verifies this independently of title or revision.

Registration verifies all retained identities, exact active content and edges,
unique IDs, and an acyclic graph before recording `registered_revision` and
`registered_graph`. The graph snapshot binds subsequent lifecycle reads to the
registered revision. Retired tasks stay readable but do not project or dispatch.
A collision, drift, missing row or incomplete reconciliation blocks registration.
Retry matching registrations in place; an already registered revision produces
no additional history event. Until registration succeeds, lifecycle operations
and fresh task projection remain blocked. Preserve the last published task map.

## Execute and recover a formal task

```sh
python3 SCRIPT --ledger LEDGER --context DRAFT start T1 --evidence /absolute/dispatch.md
python3 SCRIPT --ledger LEDGER --context DRAFT complete T1 --evidence /absolute/accepted-receipt.md
python3 SCRIPT --ledger LEDGER --context DRAFT reopen T1 --evidence /absolute/accepted-invalidation.md
python3 SCRIPT --ledger LEDGER --context DRAFT sync
python3 SCRIPT --ledger LEDGER --context DRAFT check
```

The coordinator supplies real dispatch, accepted completion or accepted
invalidation evidence under existing workflow gates. Workers return receipts;
they do not update Beads. Before starting, dependencies require accepted
completion. `open`, `in_progress` and `closed` map to dashboard `pending`,
`in_progress` and `done`. An external close is never acceptance. A closed task,
or a task with acceptance evidence, must match the accepted close's durable
transition and full status-event set. External reopening and reclosing therefore
blocks advancement even when the issue is closed again.

Under the ledger lock, the helper first makes the stale notice durable, then
persists one pending operation containing identity, expected status transition,
unique actor, revision, timestamp, evidence pointer and prior status-event set.
It runs the guarded `bd update --if-status`, reads the issue and audit events,
and confirms one new event with that actor and exact prior/target statuses.
It then atomically finalizes evidence, clears the intent and appends one event.
Event UUIDs and actors establish correlation; second-resolution timestamps or
the final status alone do not. Reads verify the pinned workspace, issue identity,
registered content and edges. Ambient Beads/server overrides are discarded;
the CLI uses sandbox mode with metrics disabled and verifies local embedded
storage. Each isolated invocation sets `BD_BACKUP_ENABLED=false`,
`BD_EXPORT_AUTO=false` and `BD_DOLT_LOCAL_ONLY=true` in its subprocess
environment. Preflight and guarded writes verify that Beads reports all three
effective values. Sandbox mode also disables automatic pushes. The helper
retains the actual `HOME` value and leaves persistent settings intact, so
normal Beads commands can still back up, export and sync.

A failed or lost CLI response always receives read-back. `sync` finalizes a
confirmed pending operation without replaying the external write. If no write
occurred and the original event set remains intact, retry the original lifecycle
command with the same unit and evidence. Before retrying an unwritten mutation,
the helper revalidates the registered active graph and acceptance evidence;
starting also requires dependencies to remain accepted and complete.
Other lifecycle operations stay blocked until that intent resolves.
Conflicting or inconclusive events require operator
reconciliation; never clear an intent or adopt an external transition by hand.
Completion retries preserve their original evidence and time. Reopening retains
the first dispatch time and clears current completion evidence.

The first nonblank `FLOW.json` `next` line is reserved for
`Beads task status is stale; run ledger sync.` while status is unavailable,
inconsistent, pending or unregistered. Coordinator edits of `next` take the
same dashboard lock and preserve this line. Successful verified projection
replaces the complete active task map and removes only that notice, retaining
unrelated coordinator text and fields. A failure before the notice is durable
blocks the external mutation. A later dashboard failure retains recoverable
ledger evidence. Fix projection and run `sync`; do not replay work.

`check` inspects schema-2 metadata offline and explicitly reports that it has
not checked live status. Use `sync` for a live consistency check and the existing
dashboard validator for full schema validation. Historical schema-1 formal
records remain readable without `bd`; their mutations and new formal schema-1
initialization are rejected. Rollback freezes formal writes until a compatible
workflow and helper are restored. Do not migrate active historical flows.

## Initialize or migrate a standalone ledger

Prepare a reviewed JSON seed from the
[current-view skeleton](coordinator-templates.md#ledger-and-current-view).
Retain all authority, approval tuples, dispatch records, task/report pointers,
invalidations and remaining-stage metadata. Each task has a unique `unit_id`,
verbatim plan `title`, `status` (`pending`, `in_progress` or `done`), nullable
ISO-8601 `started_at` and `completed_at`, `report_refs` and
`accepted_state_ref`. Optional `dashboard_id` supplies a stable projection key
when the dashboard uses a different ID; keep projection keys distinct.

```sh
python3 SCRIPT --ledger LEDGER init --seed /absolute/path/reviewed.json
python3 SCRIPT --ledger LEDGER init --seed /absolute/path/reviewed.json --flow /absolute/path/FLOW.json --history /absolute/path/old-ledger.md
```

Choose one initialization command. The second explicitly migrates reviewed
metadata and links the original Markdown history without modifying it.
Migration is opt-in; do not migrate active flows merely because this helper
exists. Never infer historical times from estimates, file modification times,
resume time or `updated_at`. Leave unknown times `null`.

Standalone initialization adds `ledger_schema: 1`, `updated_at`, a compact `history` array
and `dashboard_path`. This JSON becomes the single canonical current view;
the old Markdown remains historical evidence. Review metadata updates under
the existing gate rules; preserve the command-owned task fields and history.

## Record standalone lifecycle events

```sh
python3 SCRIPT --ledger LEDGER add task-7 --title 'Exact plan task heading' --dashboard-id task7
python3 SCRIPT --ledger LEDGER start task-7
python3 SCRIPT --ledger LEDGER complete task-7 --evidence /absolute/path/accepted-receipt.md
python3 SCRIPT --ledger LEDGER reopen task-7 --evidence /absolute/path/invalidation.md
python3 SCRIPT --ledger LEDGER recover-time task-7 --field started_at --at 2026-11-12T10:00:00Z --evidence /absolute/path/timestamped-spawn.md
python3 SCRIPT --ledger LEDGER sync
python3 SCRIPT --ledger LEDGER check
```

`add` records a newly planned task; omit `--dashboard-id` when the stable task
key already matches the dashboard. Run `start` at the first implementer
dispatch. It records the real clock time once. Run `complete` only after the
existing acceptance gates pass, with the accepted evidence pointer. Repeating
completion preserves the original completion time. Run `reopen` when accepted
completion is invalidated; it retains the original start and clears completion.
Elapsed time therefore includes reviews, retries and pauses.

Use `recover-time` only to fill a missing timestamp from authoritative timestamped
evidence. It cannot replace a known time. A missing timestamp alone does not
justify another worker dispatch or invalidate known source state.

## Standalone projection and recovery

When initialized with `--flow`, each lifecycle mutation projects supported task
status, title summary and known times to the existing schema-1 dashboard.
Summaries fit the dashboard's 200 UTF-16-unit limit; truncation reserves one
unit for `…` and preserves complete Unicode characters.
Unknown times are omitted. Gate, dispatch, authority and role-result metadata
stay canonical in the ledger; the dashboard cannot approve execution.

The ledger owns the dashboard's entire task map; include every projected task
in the reviewed seed. Other dashboard fields remain unchanged except `updated_at`.
Writes serialize among cooperating helper processes with POSIX file locking
and atomically replace each file. Persistent `.lock` files protect lock identity;
retain them beside their ledger or dashboard while either remains in use.
The ledger is written before the dashboard. A projection failure can therefore
leave a valid new ledger and a stale dashboard. Preserve the ledger, correct the
reported dashboard problem, then run `sync` and `check`; do not replay the task
event or hand-copy timing fields. Retrying a lifecycle command also repairs the
projection. `check` checks ledger/projection consistency; run the dashboard's
existing full schema validator separately. The helper does not bundle or import
that plugin validator. Without `--flow`, ledger operations work independently.
