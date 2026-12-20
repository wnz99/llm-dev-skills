# PR Creation And Sub-Agent Loop Review

Read this file when the operating mode is **PR creation plus loop review** or
**Existing PR loop review**, before preparation. It extends the `SKILL.md`
workflow; every rule in `SKILL.md` still applies. The goal is to keep the PR reviewable while converging
on zero unresolved high- or medium-severity findings.

## A. Prepare And Open The PR

The author/controller resolves required `wnz-ship` through host skill discovery
before any shipping action, using the obtain/missing-dependency rules in
`SKILL.md`. If missing, stop publication and report the prerequisite; do not
substitute a local creation checklist or direct platform command.

Apply `wnz-ship` with the authorized change scope, intended source/target,
draft status, language requirements and verification evidence. It owns the
commit/push preparation within authorization, title/body template, platform
commands, duplicate detection and published-artifact verification. Capture its
verified request identifier/URL and pushed head for later review comments.
Shipping does not establish independent approval; continue with the fresh
review loop below.

For an already identified existing PR, skip creation and start section B.
Only a requested title/body refresh invokes `wnz-ship`; inspection, comments
and fix pushes retain their existing review workflow. This handoff does not
add support for review hosts that this review package cannot inspect or post to.

## B. Run Review Loops

Each loop has four phases: spawn independent review, post comments, fix, verify.
Every review loop uses the fresh-context dispatch contract in `SKILL.md`,
including loops run after pushed fixes.

Capture the first loop's base commit and reviewed file set. Preserve the full
original boundary using SKILL.md's qualified evidence reuse rule. Review fixes,
affected contracts/consumers and uncovered scope fresh; carry forward only
qualifying independent evidence. Do not restart unrelated analysis or narrow
the boundary to only the latest fix commit.

1.  **Spawn independent sub-agent reviewers**
    *   Apply the Fresh independent dispatch contract in `SKILL.md`. Use a
        newly dispatched qualified native reviewer leaf; unavailable capacity
        or isolation leaves review incomplete. After fixes change the diff, start a new review pass
        rather than resuming the prior review context.
    *   Also follow any repository-specific review policy that does not
        conflict with the mandatory fresh native review contract.
    *   Ask each reviewer to classify findings as High, Medium, Low, or Nit.
        High and Medium are blocking. Low and Nit are optional unless the user
        explicitly says otherwise.
    *   Ask reviewers to return file/line references, impact, evidence, and a
        concrete fix suggestion for every High/Medium finding.

2.  **Post a PR comment for every loop**
    *   Use [comment-format.md](comment-format.md) for the standard finding and
        summary templates and multilingual rules, adding the loop metadata below.
    *   Post one top-level PR comment per loop, even when the loop finds no
        blocking issues.
    *   Include the loop number, reviewer identity, reviewer model, reasoning
        effort when the host exposes it, verification commands run, and a
        severity summary. State any user override. Otherwise identify the
        host-specific default in `SKILL.md`. When the host cannot expose the
        resolved model identity, state exactly:
        `Exact model unavailable from host/provider.`
    *   For every High/Medium finding, include the file/line, impact, and planned
        resolution. If using inline review comments is practical, prefer inline
        comments for concrete code findings and still post the loop summary.
    *   If no High/Medium findings remain, explicitly state that the loop found
        no unresolved blocking findings.

3.  **Fix blocking findings**
    *   Resolve every substantiated High and Medium issue before starting the
        next loop.
    *   For authorized fix work, default to the latest Sonnet available on
        Claude with the host's effort default, or `gpt-6.1-sol` with `medium`
        effort on Codex.
        Pass these controls when dispatching a fixer; disclose host model-selection
        limitations. Keep user overrides and unavailable-control handling as in
        `SKILL.md`. Fixers do not review their own fixes; fresh re-review uses
        the reviewer defaults.
    *   For confirmed dead-code findings, require discovered `wnz-dead-code`
        in cleanup mode within the authorized fix scope. Attach its evidence
        contract, run fresh checks, then require a fresh independent audit of
        the complete original scope. Missing dependency blocks the fix/review.
    *   If a finding is incorrect or intentionally accepted, document the reason
        in the next loop comment and treat it as resolved only when the reasoning
        is concrete and evidence-backed.
    *   Do not churn on Low/Nit findings unless they are cheap, clearly useful,
        or requested by the user.

4.  **Verify and push**
    *   Rerun focused tests/checks relevant to the fixes.
    *   Commit and push fixes to the same PR.
    *   Start another review loop through the independent dispatch contract after
        the push if any High/Medium finding was fixed, disputed, or newly
        introduced.

## C. Stopping Criteria

Stop the loop only when one of these is true:

*   A fresh sub-agent review loop reports zero unresolved High/Medium findings.
*   The user explicitly stops or changes the task.
*   Progress is genuinely blocked by missing credentials, unavailable services,
    or a decision only the user can make. In that case, post a PR comment
    describing the blocker, what was already verified, and what input is needed.

Do not stop merely because one round of fixes was pushed. The final loop reviews
the latest pushed commit, using a fresh qualified native reviewer leaf. If dispatch is unavailable,
report the blocked/incomplete review; never claim a clean loop.

## D. Final User Report

Report the PR URL, loop count, final High/Medium status, verification evidence,
and any remaining Low/Nit notes or blocked checks. Keep the final response short;
the PR comments should contain the detailed loop history.
