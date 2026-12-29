# Sprint Review

## Integration after review

Both PRs merged into main. All 25 Python tests and shell integration passed after installation. See the [final report](ticket-2.md).

## Historical checks against the pilot baseline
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

## Git Reconciliation ticket-2:reconciliation (not merged)
- Subgoal: reconciliation
- Status: not merged
- Target: main (104b2629b94a83d55476855c811e07a9cccd505f)
- Evidence: target is ancestor of assigned branch and recorded commits are not in target
<!-- mlms-reconcile:ticket-2:reconciliation:104b2629b94a83d55476855c811e07a9cccd505f:not merged:3474905047 -->

## Git Reconciliation ticket-2:preflight (not merged)
- Subgoal: preflight
- Status: not merged
- Target: main (104b2629b94a83d55476855c811e07a9cccd505f)
- Evidence: target is ancestor of assigned branch and recorded commits are not in target
<!-- mlms-reconcile:ticket-2:preflight:104b2629b94a83d55476855c811e07a9cccd505f:not merged:3474905047 -->

## Ticket 2
Both changes passed independent CLI checks, combined shell integration and 22 Python tests. Issue #2 is on 0886899, issue #3 on 2fa5e41. At pilot close both commits were on separate branches awaiting integration. The two decision records preserve their separate scopes.

## Retrospective
Use the actual implementation commit for reconciliation. The shared starting point alone suggested an integrated branch before implementation. Continue with a supervised experiment covering dependencies and worker interruption.

## Verification on 51dd1b4

The coordinator reviewed the combined changes and verified the installed command interface. All 35 Python tests and the shell suite passed. Both installers and the generated package produced identical files. A separate fixture delivered a rework message, refused a stale review and allowed closure after a correction and fresh evidence.

The fixture used a local receiver and synthetic review profiles. It exercised the UI requirement without claiming a real product walkthrough. Before the next project trial, select the actual project commands and profiles, then connect the authorized caller channel. Keep the PR open for human review.

## Reliability review for PR #6

All 45 Python tests and the shell integration suite passed. Ten new regression tests cover overlapping attempts, a pause during verification, busy locks, interrupted processes, command substitution, linked checkouts and missing or modified review artifacts. The final guide check confirmed the installed instructions require both a UI report and a screenshot.

An isolated caller used the installed DOT prompt and a local receiver. A deliberately failing counter test led to rework. The coordinator rejected a weaker command and a missing worker commit. Chrome verified repeated resets after the fix. Removing the screenshot blocked publication. Restoring the reviewed evidence allowed one consolidated ADR to be published and its scratch context to be removed. The receiver observed the blocker, question, rework and final success.

The test exercised a local CLI worker and a browser fixture. Live DOT delivery and project-specific TypeScript and Refine reviews still need an appropriate host and ticket. The caller selects the relevant skills and remains responsible for reviewing their output.
