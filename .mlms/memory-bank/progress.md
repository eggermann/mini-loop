# Progress

## Done

- Ticket 2 completed. After review and regression fixes, PRs #4 and #5 merged into main at `e56e565` and `342f55b`. See the [final report](ticket-2.md).

## In Progress

- No active pilot work.

## Next

- Consider a supervised trial covering dependent tasks and worker interruption.

## Historical checks against the pilot baseline

The entries below describe the branches at the time of each check against `104b262`. Both branches initially pointed at that same commit.

## Git Reconciliation reconciliation (merged)
- Subgoal: reconciliation
- Status: merged
- Target: main (104b2629b94a83d55476855c811e07a9cccd505f)
- Evidence: assigned branch tip is an ancestor of target
<!-- mlms-reconcile:reconciliation:104b2629b94a83d55476855c811e07a9cccd505f:merged:840393359 -->

## Git Reconciliation preflight (merged)
- Subgoal: preflight
- Status: merged
- Target: main (104b2629b94a83d55476855c811e07a9cccd505f)
- Evidence: assigned branch tip is an ancestor of target
<!-- mlms-reconcile:preflight:104b2629b94a83d55476855c811e07a9cccd505f:merged:840393359 -->

## Pilot start
Base 104b262. Both fresh branch tips equal main. The initial ancestor check has no implementation evidence yet. Issues #2 and #3 have independent ownership.

## Coordinator verification checkpoint
- Reproduced duplicate API subgoal lookup on 104b262 in a temporary project with two worktrees. Verified no supported preflight command on the baseline.
- Issue #2 passed an independent exercise with invalid selectors, isolated reviews, identical evidence and idempotent reruns.
- Issue #3 passed an independent exercise with simultaneous blockers, a held lock, target changes, stale drafts and successful scoped cleanup.
- A live read-only preview reported two running workers and two unfinished subgoals. The integrated snapshot is under test.
- User authorized one commit per issue and both branch pushes. The report was initially kept local.

## Review of candidates
Both worker checkpoints arrived with ticket 1 and were inspected independently. For #2, confirmed scoped and unscoped behavior, nested lookup in the shell suite, duplicate protection and rejection of unsafe IDs. For #3, verified simultaneous blockers in an isolated CLI test. Snapshot and timestamp comparisons showed no writes. A later changed destination blocked completion.

## Issue #2 verified
088689908efa4dc21f41b35d956f10390266b1ca
The coordinator verified separate runs with identical IDs, invalid selectors, nested subgoals and repeated evidence. The shell suite and targeted review tests passed.

## Git Reconciliation ticket-2:reconciliation (not merged)
- Subgoal: reconciliation
- Status: not merged
- Target: main (104b2629b94a83d55476855c811e07a9cccd505f)
- Evidence: target is ancestor of assigned branch and recorded commits are not in target
<!-- mlms-reconcile:ticket-2:reconciliation:104b2629b94a83d55476855c811e07a9cccd505f:not merged:3474905047 -->

## Issue #3 verified
2fa5e4182ca4c0cd7b0539b2033f2fa9ea246975
The coordinator verified advisory readiness, non-mutation and locked revalidation after changes. All 22 Python tests, shell integration and the independent combined workflow passed.

## Git Reconciliation ticket-2:preflight (not merged)
- Subgoal: preflight
- Status: not merged
- Target: main (104b2629b94a83d55476855c811e07a9cccd505f)
- Evidence: target is ancestor of assigned branch and recorded commits are not in target
<!-- mlms-reconcile:ticket-2:preflight:104b2629b94a83d55476855c811e07a9cccd505f:not merged:3474905047 -->

## Pilot outcome
Both workers accepted independently. Verified the remote branch tips and the unchanged main commit. No CI results. The pilot ended before integration. The final report includes the subsequent review and merges.

## Verification and portable memory

The coordinator integrated the setup and verification work in [51dd1b4](https://github.com/eggermann/mini-loop/commit/51dd1b4a7b0c612bc664ada5f7ac1ec811c914c0). The setup change protects local state in new clones once the ignore file is committed. The verification work binds tests and review evidence to the integrated checkout and assigned worktrees. Application and project-memory changes are separate commits.

## Reliability follow-up for [PR #6](https://github.com/eggermann/mini-loop/pull/6)

[d696919](https://github.com/eggermann/mini-loop/commit/d69691976409c997bd3cc9dfb1865cf5009bf547) prevents an overlapping retry from replacing an active check. Results can be recovered after lock contention. The coordinator verifies the exact commands, integrated worker tips and local review artifacts before declaring success. The [completion decision](../decisions/bind-goal-success-to-verified-source.md) links the [recovery procedure](../decisions/serialize-checks-and-recover-recorded-results.md).
