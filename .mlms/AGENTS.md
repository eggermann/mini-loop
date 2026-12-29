# AGENTS.md

## Codex Workflow

The primary checkout holds versioned `.mlms/` and temporary `.mlms.sup/<run>/<subgoal>/`. Only the coordinator sets `MLMS_ROLE=coordinator` for shared updates. Workers use read-only access and send checkpoints and proposals to the coordinator. Keep local paths, execution IDs, runtime handles and raw logs out of versioned memory.

Before implementation:

1. Resolve application root, branch, worktree, shared MLMS root, and active GOAL/subgoal.
2. Read `<mlms-root>/projectBrief.md`, shared accepted decisions, assigned parent/subgoal, relevant handoffs, and dependencies.
3. Identify current phase from the active execution context. Load only relevant branch/worktree detail; global accepted decisions remain visible.

During work:

1. Keep changes small; preserve the Markdown memory and subgoal model.
2. Record Git assignment and evidence on the existing subgoal.
3. The coordinator reloads and updates shared memory under the MLMS update lock.
4. Verify every acceptance criterion against the integrated code. Run required checks and assigned reviews, including the UI journey for UI changes. Report failures and repeat after corrections. Keep work open while required evidence is missing.
5. Keep application and MLMS commits separate. Never push or merge automatically.

## Nested Mini-Loops and Subgoals

Do not infer nesting from MLMS existence alone. A repeated GOAL is a child only when its parent is unfinished, the goal is narrower, and completion advances the parent. Record parent GOAL, child GOAL, status, acceptance criteria, and handoff in `subgoal.md`.

In `auto`, the coordinator manages subgoals only when the goal needs them. Prefer parallel work for independent, ready siblings with authorized delegation and distinct application branch/worktree assignments. Use the execution environment's authorized way to start workers. For sequential work, resume the active child or start the lowest pending child whose prerequisites are met. Select the unique assigned child for the current checkout and stop on ambiguity. Maximum nesting depth is 3. Continue while safe, verifiable progress is possible and pause when input or permission is needed.

On child completion, preserve result, verification, and next action in parent progress, active context, and sprint review. A child cannot complete its parent GOAL. The coordinator consolidates proposals, resolves conflicts within its authority and asks the user when needed. After verified parent success use `complete --success` with the reviewed cursor and digest. Keep drafts on failure. Retry pending publication with `clean`. Never delete scratch manually.

## Memory Updates and Commits

After meaningful work, update active context, progress, decision log, sprint review, retrospective, and handoff as appropriate. Preserve conflicting decision proposals; do not silently promote them. Merge evidence alone does not complete a subgoal or parent.

Review the root `.gitignore` added or extended during initialization for the application commit. Application and MLMS commits use separate permissions. Commit only after green checks and review, with explicit relevant paths. Do not create empty commits. No automatic push or merge. Never delete embedded `.mlms/` during migration.
