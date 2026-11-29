# {{FLOW_ID}} — Discovery

## Evidence

Record source locations and verified behavior.

## Decisions and open questions

Distinguish user decisions from examples and pending choices.

## Execution binding

Before new formal planning, record exactly one fenced JSON object with an
`execution` key, following the host-discovered executor's ledger reference.
Include `mode: "beads"`, stable `flow_id`, canonical permanent `checkout`,
project `workspace`, issue `prefix` and canonical `ledger_path`. Resolve the
workspace and prefix using WORKFLOW.md, with authorized existing storage or a
private project workspace. Linked worktrees reuse this binding. Record preflight
evidence and visibility authorization. Do not initialize an absent workspace or
create tickets before approved registration. Initialize the same schema-2
ledger with a PENDING gate before review; preserve its history through registration.

## Resume

Record the next action and blockers. Keep supported review/approval/task summaries in FLOW.json, with evidence pointers to the executor's authoritative ledger and reports outside this draft folder. Recover those canonical artifacts before resuming dependent execution; dashboard summaries cannot approve executor gates.
