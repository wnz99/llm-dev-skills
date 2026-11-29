---
type: Reference
title: Flow plugin development
description: Runtime ownership, quality commands and extraction provenance for the shared flow plugin.
---

# Flow plugin development

This component runs directly from Bun source and is private. `herdr-plugin.toml` declares the dynamic runtime entrypoint; `launch.sh` preserves the target pane's cwd. `src/main.ts` launches the terminal dashboard and `src/checkFlow.ts` validates drafts read-only. `src/flowCore.ts` owns schema 1 and the 13 steps. Setup assets live under `setup/` and are part of the same versioned bundle.

Schema 1's historical `ticket` key is the required arbitrary local flow ID. `linear_id` is an independent optional association: omission and explicit `null` both parse to `null`. No local ID, directory, title or branch implies a Linear issue. Live targets come only from explicit Linear IDs and PR numbers; a flow with neither makes no provider calls. Directory identity still owns dashboard selection, including historical records whose local ID differs from their folder.

New formal producers use the executor's schema-2 ledger and local Beads task
status. They still emit schema-1 FLOW.json; the plugin does not invoke `bd` or
load its skill. Old and new records share these readers. The producer's reserved
stale notice uses the first nonblank `next` line, so the existing NEXT renderer
shows it while preserving the last verified task map. Registration and accepted
evidence remain producer concerns, not dashboard authority.

`selectCurrentTicket` prefers an unfinished branch match, then the newest active flow, then the newest paused flow. `DashboardState.selectionMode` distinguishes automatic selection from explicit keyboard navigation. Reloads recompute automatic selection; a manual choice survives while visible in the same repository and branch. Context changes or a missing/hidden selection restore automatic selection and reset the viewport when its context or selected directory changes.

`dashboardSummary.ts` projects only recorded state into typed rows: title, NEXT, the phase list, then source and timestamp metadata. It never renders evidence, approval bodies or review history, including after scrolling, except the latest plan-review cycle/round on step 4 and final/PR review cycle/round on step 11. The latter is labelled `PR + review loop + merge`; rounds come only from recorded reviews. Completed items missing either timestamp show `no timing` rather than an unexplained blank elapsed value.

`dashboardList.ts` builds the phase list. It covers 13 steps, with tasks nested under execution. Each row comes from its own step or task record. Only open items consult the flow status, so they read running, paused or not closed. An earlier step without a record is not recorded; nothing is inferred. Elapsed is wall-clock `completed_at − started_at`. For an open item in an active or paused flow it is `now − started_at`, using the session clock in `DashboardState.now`. A done flow shows `not closed` and no time. List rows carry owned tone spans so a status glyph, label and time can differ in color. Rows are built to fit their width; if a row is ever clipped, it falls back to a single tone.

`terminalText.ts` owns typography: ANSI/control sanitization, grapheme-aware width and clipping, and the owned SGR allowlist. Tone is assigned where a row is built, so external titles or IDs that begin with words such as `NEXT`, `PR` or `Blockers` get no semantic style.

`flowCore.ts` validates the optional timing fields: offsets are required, instants are compared rather than strings, `completed_at ≥ started_at`, no time is later than `updated_at`, and `active` appears only on the current step of a non-done flow. Legacy string task values remain valid. `dashboardView.ts` owns the header (whole parts ranked so flow ID and status outlast branch and directory), selector (only with several visible flows), viewport dimensions, scroll bounds and the footer, which is built from whole priority-ordered items and drops items that do not fit. Plain renders default to no styling; sessions enable styles unless `NO_COLOR` is present.

`terminalInput.ts` owns bounded SGR mouse framing before a session-owned readline stream: Bun/Node readline otherwise splits mouse packets into keyboard events. Only wheel presses become scroll commands; mouse clicks/releases are consumed. Partial mouse packets retain at most 64 characters and expire after 75 ms without data; ambiguous Escape prefixes flush after 30 ms. The exit keys `q` and raw Ctrl-C cannot occur in a valid SGR body; they reset framing and reach readline immediately, including during malformed packets. Session cleanup removes data/key listeners, closes the decoder/stream, aborts requests, disables mouse reporting and restores raw mode, cursor and alternate screen.

Run `bun run check` for formatting, Knip, Fallow, strict TypeScript, ESLint and Bun tests. `bun run format` explicitly formats component-owned files. `bun run build` is a source-component compile check rather than a distribution bundle; Herdr launches source. Tests cover schema rejection, terminal-control injection, linked-worktree discovery, network/process cancellation, stale live results, raw-mode cleanup and CLI diagnostics. Fixture validation covers the bundled setup example.

The working TypeScript quality baseline comes from `wnz99/repo-starters/profiles/typescript`; component tool pins live in `package.json` and `bun.lock`. Git hooks, repository CI, skill installation and release decisions remain owned by the existing parent repository. No root hook or cloud configuration is introduced by this extraction. Starter tooling is CC0-1.0; parent-repository licensing applies to this component.

Runtime source was extracted from the cc-monorepo `.agents/feature-flow/status` implementation, compared against ma-ai `tools/herdr/flow-status`. Both use the same schema-1 13-step format. The newer Zod validation is retained. Project-specific plugin IDs and the Linear environment variable were replaced with `herdr.flow-status` and `LINEAR_API_KEY`. Terminal rendering and runtime lifecycle are separated to satisfy the reused quality gates while retaining behavior tests.

The old repository-local source files still have their own tests/documentation consumers and are not removed by this machine-level plugin migration. Herdr's old per-project registrations and VM snapshot installations are retired only after the shared plugin passes smoke verification. Historic repo workflow loaders need a separate scoped migration; the bundled setup procedure performs that safely when invoked for each repository. This bundle does not rewrite old approvals, drafts or GSD records.

Git worktree inventory owns primary-checkout discovery. Separate metadata is not treated as a project directory. A primary checkout with separate metadata falls back to its actual top-level directory. If a linked worktree has separate metadata and Git cannot identify the primary checkout, status reports unavailable rather than reading another checkout's records.
