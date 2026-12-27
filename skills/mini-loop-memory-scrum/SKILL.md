---
name: mini-loop-memory-scrum
description: Use for a Mini-Loop GOAL, project memory, Scrum plan and review cycles, or coordinating workers on subgoals with shared checkpoints and user decisions.
---

# Mini-Loop Memory Scrum Skill

Use this skill when user wants persistent project memory, Roo Code Memory Bank compatibility, Scrum/Vibe planning-review-retro flow, autonomous build-plan-review loops, or guarded auto-commit after green checks.

Unless user explicitly overrides behavior, treat this file as source of truth for loop rules, safety rules, commit rules, and stopping conditions. Do not require user to restate them in each prompt.

## Mode Flag

Support optional prompt flag:

```text
Mode:
<mode>
```

Available modes:

- `auto`: Default. Work autonomously toward the GOAL. The coordinator handles direct work and manages subgoals when needed.
- `orchestrate`: Compatibility alias for `auto`. It follows the same rules as auto.
- `guided`: Build plan, implement one smallest useful slice, run checks, review diff, update memory, then stop and ask for direction.
- `review`: Review existing work, run available checks, inspect diff, update memory if useful, and do not run a broad implementation pass.
- `init`: Resolve canonical application identity, then initialize the MLMS context only when no legacy embedded memory requires migration. Do not run implementation loop.

If `Mode:` is omitted, use `auto`.

### Required verification in auto

For every implementation goal, including one handled directly, use the [verification workflow](references/orchestration.md#verify-the-integrated-goal). Start or resume one run on the coordinator branch. Preserve the caller's acceptance criteria, required commands, selected review skills and authorized reply channel. Set `--review-skill` for each supplied profile, `--require` for each additional command and `--ui-story` for user-visible changes. Pin approved argument arrays with `--commands`. Plan `--require integration` before assigning linked worktrees. Avoid applying unrelated profiles.

Verify linked worker commits are integrated and their worktrees clean. Execute required commands sequentially through `check`. Settle pending attempts with [recover-check](references/orchestration.md#command-identity-and-recovery) before retrying the same arguments. Inspect the actual diff, use the requested skills, and save a [structured report](references/orchestration.md#review-evidence) before each passing `attest` against the snapshot reviewed. Include the browser PNG and its hash for `ui-story`. Exercise relevant UI stories in the browser and report uncovered cases. A missing check, unavailable skill or skipped required journey blocks success. Treat preferences separately from defects. Verify the integrated code independently of worker claims.

On failure, [relay the rework notification](references/orchestration.md#return-messages-to-the-caller), diagnose, correct and repeat verification in the same run. Use the progress rules below. Relay blockers and decisions to the caller. Only finish successfully with `preflight.ready`, a fresh `status --full`, `complete --success` and no pending publication. Always close the handoff with a copyable prompt for the caller listing skills used, results, remaining gaps and next action.

### When to coordinate subgoals

If the current goal can be handled directly, the coordinator keeps the work. A backlog item or an old `.mlms.sup/` directory is insufficient to start orchestration. When the current goal has a narrower, independently verifiable subgoal to start or resume, the coordinator manages it. Read [Orchestration](references/orchestration.md) when coordinating or resuming such work. Continue an existing run by its recorded ID.

Prefer parallel execution for independent, ready subgoals when delegation is authorized and their branch/worktree assignments are distinct. The execution environment determines how each worker starts. Start ready workers up to the available slots before waiting. Run dependent work in order. Creating or messaging separate Codex chats requires the user's authorization. When delegation or safe isolation is unavailable, the coordinator handles the subgoals in sequence. A worker follows its assignment through its checkpoint and hands control back.

## Trigger

Use this skill when user mentions:

- `GOAL:`
- memory bank
- Roo Code Memory Bank
- scrum-vibe-flow
- mini-loop
- autonomous loop
- proactive code control
- auto-commit loop
- project brief initialization
- sprint review loop

If user did not provide a clear goal, ask:

```text
GOAL:
What are we building, fixing, or improving?
```

If user already provided a clear goal, do not ask again.

## Repository Setup

At start of project, inspect repository.

The coordinator initializes these files at `<mlms-root>` and preserves existing content.

- `projectBrief.md`
- `AGENTS.md`
- `memory-bank/`
- `memory-bank/activeContext.md`
- `memory-bank/productContext.md`
- `memory-bank/progress.md`
- `memory-bank/decisionLog.md`
- `memory-bank/systemPatterns.md`
- `memory-bank/sprintReview.md`

Do not overwrite substantial existing files without preserving content.

## Canonical Repository and Context Resolution

Installed runtime helpers live in `bin/`; templates live in `bin/templates/`.

Before reading project memory or implementation work:

1. Run installed `bin/resolve-project.sh` against current checkout.
2. Record `application_root`, current `branch` (or `DETACHED`), `worktree_root`, `git_common_dir`, and `mlms_root`.
3. The default root is `<application_root>/.mlms` in the primary worktree. Stop on ambiguous identity, nested Git metadata or unresolved legacy memory. Only the coordinator writes shared files. Workers use read-only access and send reports and ADR proposals through their execution channel.
4. The coordinator runs `MLMS_ROLE=coordinator bin/init-project-memory.sh <application_root>` once per clone, even when memory is already tracked. This adds durable exclusions to the project .gitignore and keeps local fallback rules. Review the .gitignore change for the application commit. Set this role only on coordinator commands. Keep the primary checkout on its original branch throughout the run.
5. Run `bin/select-context.sh <worktree_root>` to get `context_root`, `subgoal_id`, and stable `execution_id`. Never select by folder basename alone.
6. Load shared project vision and accepted decisions, then parent GOAL, assigned subgoal, and relevant handoffs and dependencies.
7. In `auto` and its alias, use the progress and stop rules below. Existing `Used` and `Maximum` entries are legacy bookkeeping. The autonomous workflow does not call `bin/loop-budget.sh` by default.

Version the brief, memory bank and accepted `decisions/*.md` in application Git. Keep scratch, locks, tickets, runs, counters and archives local. Use `bin/mlms-lock.sh <application_root> -- <update-command>` for coordinator edits. Built-in mutation commands already take the lock. Commit permitted durable paths with `bin/mlms-commit.sh <application_root> <message> <mlms-relative-path>...`.

An explicit local `mlms.root` retains external memory and the existing `subgoals/` layout. Finish those runs there. Never move active state or change roots mid-run.

## Nested Mini-Loops and Subgoals

Do not infer nesting from the existence of an MLMS repository alone. Treat a repeated
invocation as a **subgoal** only when all of these are true:

1. The current context records a parent GOAL that is not completed, cancelled,
   or superseded.
2. The new GOAL is narrower than the parent GOAL.
3. Completing the new GOAL directly unblocks or advances that parent GOAL.

Otherwise, resume the existing goal, replace it as explicitly requested, or
ask whether the new GOAL is a replacement or child when intent is ambiguous.
The parent GOAL remains the authority for scope and completion.

Sibling subgoals may run in parallel only when each is intentionally assigned to an independent application branch/worktree. Record assignment in each existing `subgoal.md`; keep parent GOAL and accepted global decisions shared. An execution must select the unique active subgoal matching its current branch/worktree. If assignment is ambiguous or multiple subgoals match, stop and report conflict. Unassigned active subgoals do not become the default for every worktree.

Keep nested depth capped at 3. Only the coordinator opens child contexts. Resume the active child first and start ready siblings in creation order when working sequentially.

### Subgoal layout and handoff

Follow [the orchestration commands](references/orchestration.md#subgoal-contexts-and-decisions) for both delegated and coordinator-handled subgoals. Each context lives in `.mlms.sup/<run>/<id>/`. Nested children live in `<parent>/subgoals/<id>/`. Load the shared brief, accepted ADRs, parent goal, prerequisites and prior handoffs. Record criteria, why the work is needed, Git assignment and relevant commits in the generated `subgoal.md`.

Workers return claims and evidence. The coordinator verifies results, records blockers, and writes the handoff, evidence and next action in `subgoal.md` and the parent memory bank. Mark `## Status` as `completed` only after satisfying the child criteria. Keep blocked work open. A child cannot complete its parent.

### Parent completion cleanup

Review the integrated result and summarize it in parent memory first. Resolve conflicting proposals before publication. Use `complete --success` with the reviewed cursor and subgoal digest to promote approved decisions and remove reviewed scratch files. A plain `complete` retains scratch. Use `clean` to retry pending publication. Never recursively delete scratch or remove unknown files.

## Git Evidence and Decision Scope

Use Git as evidence for implementation association and merge state. Record relevant app repository, branch, worktree, commits, base/target branch, review, and merge evidence on the existing subgoal. Merge status is `merged`, `not merged`, or `unknown`. Use ancestry for normal merges. Branch deletion is never proof. A squash merge without reliable local evidence remains `unknown`.

At loop start, after an implementation commit and during review, the coordinator records local Git evidence with `bin/reconcile-subgoal.sh <application_root> <subgoal-id> <target-branch> --run <run-id>`. Use the exact run ID from the parent goal, including for nested children. With in-repo memory, omitting the selector requires a unique match across runs. For legacy external memory omit `--run`.

The helper updates existing subgoal evidence, progress, and sprint review idempotently under lock. Preserve handoff and acceptance criteria. Reconciliation leaves subgoal status active: evaluate criteria and verification yourself, then mark completed only if all conditions are met. Reevaluate parent GOAL; required remaining child work keeps it open. Merge never completes a subgoal or parent GOAL by itself.

Decision log keeps existing accepted decisions. Mark decisions as project-wide accepted, goal/subgoal scoped, branch proposal, or superseded. Preserve conflicting proposals and expose conflict; do not promote either to project-wide accepted until explicitly resolved. Accepted global decisions remain visible to every execution.

## Core Loop

Work in small, reviewable slices:

`GOAL -> resolve app/worktree/MLMS -> read scoped context -> plan -> implement smallest slice -> run checks -> review diff -> lock/reload/update MLMS -> separately commit if permitted -> continue or stop`

Do not skip review, retrospective, or memory updates.

## Default Autonomous Settings

- `max_subgoal_depth: 3`
- `auto_commit: ask-first` (legacy alias for application commits)
- `application_auto_commit: ask-first`
- `mlms_auto_commit: ask-first` (separate permission/policy)
- `auto_push: never`
- `auto_merge: never`
- `auto_delete: never`
- `require_green_checks: true`
- `require_review_before_commit: true`
- `require_memory_update: true`

These defaults apply even when user prompt contains only:

```text
Use the mini-loop-memory-scrum skill.
GOAL:
<goal>
Mode:
auto
```

## Context Read Order

1. When starting or resuming, load the current goal and criteria from `projectBrief.md`, then read `memory-bank/activeContext.md` and relevant accepted decisions and handoffs. A subgoal also needs a short statement of the parent goal.
2. Before each new slice, inspect the working tree and refresh active context and any relevant decisions or handoffs that changed. Recheck shared state under the lock before writing it.
3. Open archived reviews or other memory files only when needed for a decision, check, or handoff.

## Loop Contract

For each iteration:

1. Confirm the current goal and criteria from context.
2. Select smallest next backlog item.
3. Define acceptance criteria.
4. Implement only that slice.
5. Run the required checks on the current code:
   - tests
   - lint
   - typecheck
   - build
   - executable acceptance probes and manual review where coverage is missing
6. Review the diff against GOAL and acceptance criteria with the assigned profiles. Verify applicable UI stories.
7. Workers return their checkpoint. The coordinator reloads and updates scoped memory under the MLMS lock.
8. Commit application and durable memory paths separately, only when each policy permits and checks/review are green. Never push or merge automatically.
9. Continue to next slice or stop.

## Stop Conditions

In `auto` (including its alias), continue while a safe next slice can make verifiable progress. There is no fixed round limit. After two consecutive slices without new evidence or a resolved blocker, review the plan before trying again. Continue if there is a concrete alternative within scope.

- Finish when the GOAL criteria are verified.
- Pause if progress requires a user decision or permission, or if no safe path remains after checking alternatives. This includes missing essential information, unresolvable failed checks, or conflicting working-tree changes that prevent safe edits.
- Honor any limit the user set for the run and any host limit. Record the current state and the next action when work pauses.

When coordinating workers, follow the orchestration reference to pause dispatch and gather checkpoints before continuing.

## Project Brief

Create or update `<context-root>/projectBrief.md` with:

```md
# Project Brief
## Goal
<user GOAL>
## Problem
<what pain, opportunity, or missing capability this addresses>
## Desired Outcome
<what should be true when project succeeds>
## Users / Stakeholders
<who benefits or uses result>
## Scope
### In Scope
- ...
### Out of Scope
- ...
## Constraints
- Technical:
- Product:
- Time:
- Quality:
- Security:
## Definition of Done
- Requested behavior is implemented.
- Relevant tests or checks pass.
- Memory bank is updated.
- Review notes are captured.
- Retrospective notes are captured.
- Next action is clear.
## Open Questions
- ...
```

Use reasonable assumptions when details are unknown. Label them as assumptions.

Store the file under `<context-root>/projectBrief.md`.

## Memory Bank Files

`<context-root>/memory-bank/productContext.md`

```md
# Product Context
## Purpose
<summary of project purpose>
## Users
<target users>
## Core Value
<why this matters>
## Current Scope
<current scope>
## Non-Goals
<what not to build yet>
```

`<context-root>/memory-bank/activeContext.md`

Keep local paths, execution identifiers, runtime handles and raw logs in local state. Use a short goal summary in versioned memory.

```md
# Active Context
## Current Goal
<current GOAL>
## Current Loop
Loop: 1
Phase: Planning
## Current Focus
<what Codex is working on now>
## Assumptions
- ...
## Risks / Unknowns
- ...
## Next Action
<single next action>
```

`<context-root>/memory-bank/progress.md`

```md
# Progress
## Done
- Initialized project brief.
- Initialized memory bank.
## In Progress
- Mini-loop planning.
## Next
- Create sprint backlog.
- Implement smallest useful slice.
- Review result.
```

`<context-root>/memory-bank/decisionLog.md`

```md
# Decision Log
## Decisions
### D-0001: Use Memory Bank + Scrum/Vibe Mini-Loop
Status: Accepted
Context:
Project needs persistent context across sessions and repeatable development rhythm.
Decision:
Use a memory-bank directory for durable context and a Scrum/Vibe mini-loop for planning, implementation, review, retrospective, and memory updates.
Consequences:
Codex must read and update memory-bank files during each loop.
```

`<context-root>/memory-bank/systemPatterns.md`

```md
# System Patterns
## Working Pattern
Use small vertical slices:
1. Clarify intent.
2. Plan smallest useful increment.
3. Implement.
4. Test or verify.
5. Review.
6. Update memory.
7. Commit if green and permitted.
## Quality Pattern
Every loop should include:
- acceptance criteria
- implementation notes
- verification
- review notes
- retrospective notes
- next step
```

`<context-root>/memory-bank/sprintReview.md`

```md
# Sprint Review
## Loop Reviews
No reviews yet.
```

## AGENTS.md

If missing, create:

```md
# AGENTS.md
## Codex Workflow
Before doing implementation work:
1. Resolve app root, branch, worktree, shared MLMS root, and active GOAL/subgoal.
2. Read `<mlms-root>/projectBrief.md`, shared accepted decisions, assigned parent/subgoal, and relevant handoffs.
3. Identify current loop phase from active execution context.
4. Load only relevant branch/worktree execution detail; retain visibility of global accepted decisions.
During work:
1. Keep changes small.
2. Prefer a vertical slice over broad unfinished edits.
3. Record important architectural or product decisions.
4. Run available tests/checks when possible.
5. Review diff before proposing commit.
After meaningful work:
1. Under update lock, refresh relevant `<context-root>/memory-bank/*` files from latest state.
2. Update the active execution context.
3. Update decision log without silently promoting conflicting proposals.
4. Update sprint review after review.
5. State next recommended action.
```

## Code-Control Review

Before committing, perform:

```md
## Code-Control Review
### Goal Match
- Does this change move project toward GOAL?
### Diff Scope
- Are only relevant files changed?
### Quality
- Do tests/checks pass?
- Is implementation minimal?
- Is there avoidable complexity?
### Memory
- Was `<mlms-root>/memory-bank/activeContext.md` updated under lock without local execution details?
- Was `<context-root>/memory-bank/progress.md` updated?
- Was `<context-root>/memory-bank/decisionLog.md` updated if needed?
- Was `<context-root>/memory-bank/sprintReview.md` updated?
### Decision
- Commit
- Fix first
- Stop and ask user
```

## Review Format

Append to `<context-root>/memory-bank/sprintReview.md`:

```md
## Loop <N> Review
### What Changed
- ...
### Acceptance Criteria Result
- [x] ...
- [ ] ...
### Verification Result
- ...
### Issues / Gaps
- ...
### User Demo Notes
- ...
```

Append after each loop:

```md
## Loop <N> Retrospective
### What Worked
- ...
### What Was Confusing
- ...
### What To Improve Next Loop
- ...
### Process Decision
- Continue / Adjust / Stop
```

## Scrum/Vibe Tags

- `@vibe`
- `@arch`
- `@control`
- `@debug`
- `@ship`
- `@retro`

## Output Style

Report material changes, decisions, blockers, and verified outcomes. Include checks, files, or commit status when useful for review. When coordinating workers, let MLMS checkpoints carry routine progress. Keep worker replies brief. The coordinator surfaces user decisions and verified results.

## Safety Rules

Ask before:

- deleting files, except lifecycle cleanup of reviewed files in `.mlms.sup/`
  after the parent GOAL is completed and summarized
- rewriting large existing documents
- changing public APIs
- adding large dependencies
- pushing commits
- merging branches
- deploying
- publishing packages

For normal setup files like `projectBrief.md`, `memory-bank/*`, and `AGENTS.md`, proceed without asking unless user forbids it.
