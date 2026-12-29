# Mini-Loop binds goal success to checks on the reviewed source

**Status** Proposed for review on 2026-12-27.

## Context

The [pilot](../memory-bank/ticket-2.md) found two defects during follow-up review. A separate reproducer showed that changing application code after review could leave the subgoal digest intact. The CLI could then publish ADRs even when the updated test failed.

## Decision

Require an executable test and an explicit coordinator review for successful completion. Let the caller name further checks and review skills and declare a required UI journey. Pin each check to the caller's approved argument array. Keep the first invocation binding for older callers without a command plan. A failed suite cannot be replaced with a smoke command in the same run. [Check recovery](serialize-checks-and-recover-recorded-results.md) covers retries and interruptions.

Require clean assigned worktrees on their recorded branches and verify that each worker tip is in the coordinator commit history. Check this when running integration, in preflight and again under the completion lock. Hashing both trees alone allowed tests to pass on a base that lacked the worker contribution.

Require a local report per passing review with the run, check name, reviewed source, cursor, outcome and concrete observations. For a UI journey bind a browser screenshot to the report by its SHA-256 digest. Retain report and screenshot digests in local state. Recheck the artifacts at preview and closure.

Keep review profile names, mandatory checks and command definitions in the target repository so they change with the project. Skill implementations live in the user's skills repository. The optional [DOT handoff](../../DOT.dot) tells the caller to inspect those rules and supply the approved plan explicitly. Installing Mini-Loop must not select a project's reviewers or grant permission to run repository commands.

Bind each result to HEAD, the index and the working files of the primary and assigned checkouts. Recheck this evidence during preview and locked completion, alongside the existing cursor and ADR digest. Run approved test arguments outside the lock and record the attempt before launching it. Invalidate earlier passes on failure or rework. Keep the run open for corrections.

Record questions, blockers, rework and closure locally. A trusted caller can receive these events after the lock is released. Final success follows verified publication. If delivery fails, the caller can recover the event from the run.

## Consequences

Each verification reads the relevant source trees. Keep output files ignored and checks sequential. Staging or committing code changes requires renewed verification. The coordinator must choose meaningful commands, inspect the actual integrated result and substantiate manual reviews. Passing exit codes cannot prove coverage, UI quality or absence of defects. The project lock cannot prevent unrelated filesystem writes.

Squash and cherry-pick alone cannot prove ancestry. An ancestor can also have been reverted. Inspect the final behavior. A fixed argument list cannot freeze external tools or their environment. A report and PNG make evidence reviewable and changes detectable. The caller remains responsible for reviewer identity, browser origin and the quality of the observations. Keep all evidence under ignored runtime paths. Existing open runs with text-only reviews need fresh reports.

See the [verification workflow](../../skills/mini-loop-memory-scrum/references/orchestration.md#verify-the-integrated-goal) and [regression tests](../../tests/test_verification.py).
