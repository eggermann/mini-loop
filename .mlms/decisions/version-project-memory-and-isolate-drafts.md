# Mini-Loop versions project memory and isolates drafts by run and subgoal

**Status** Implemented in [PR #1](https://github.com/eggermann/mini-loop/pull/1), recorded retrospectively on 2026-12-27. This follow-up also makes the Git exclusions portable.

## Context

An independent memory repository kept worktrees together, but a project clone or code review could miss the decisions behind a change. Temporary worker state, machine paths and unfinished proposals have different lifetimes from the code. Committing them would expose local details and invite conflicting edits.

## Decision

Keep the brief, project instructions, memory bank and accepted ADRs under `.mlms/` in the application repository. They follow the application branch and can be reviewed alongside the change. Resolve all linked worktrees to the primary checkout of that clone. Keep that checkout on its coordinator branch throughout the run.

Use `.mlms.sup/<run>/<subgoal>/` for temporary contexts and proposals. Nest child contexts below their parent. Keep run records, execution counters and the update lock local. [Initialization](../../init-project-memory.sh) adds four exclusions to the project ignore file and keeps a local fallback for older branches. The application commit carries the exclusions. A separate memory commit names the durable files explicitly.

Only the coordinator writes shared state, under the [update lock](../../mlms-lock.sh). Workers return checkpoints and proposals. The coordinator compares their meaning with accepted decisions, takes identical decisions once, combines complementary ones and keeps independent ones separate. Resolve contradictions within the delegated scope or ask for a decision. Leave drafts intact while a conflict remains.

## Consequences

After verified goal success the [publisher](../../orchestrate.py) checks source coverage, the reviewed snapshot and destination content. It never replaces a conflicting ADR. It verifies every destination before removing matching reviewed drafts and empty directories. Unknown files and unrelated runs survive. The coordinator remains responsible for the meaning of the decisions.

Publication can stop partway. The local run archive retains the reviewed snapshot. When `publication_pending` is true, preserve the remaining drafts, resolve the conflict or I/O problem and retry `clean` on the original branch. Verify completion before committing. Do not recreate or delete scratch by hand.

The lock coordinates cooperating processes within a single clone. Independent clones still use normal Git review and conflict resolution. [Run-scoped evidence](run-scoped-evidence.md) and the [read-only preview](preflight.md) document related safeguards.
