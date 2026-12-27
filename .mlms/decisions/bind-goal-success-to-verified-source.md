# Mini-Loop binds goal success to checks on the reviewed source

**Status** Proposed for review on 2026-12-27.

## Context

The [pilot](../memory-bank/ticket-2.md) found two defects during follow-up review. A separate reproducer showed that changing application code after review could leave the subgoal digest intact. The CLI could then publish ADRs even when the updated test failed.

## Decision

Require an executable test and an explicit coordinator review for successful completion. Let the caller name further checks and review skills and declare a required UI journey. Add an integration check for linked worktrees. Keep provider-specific selection in the optional [DOT handoff](../../DOT.dot).

Bind each result to HEAD, the index and the working files of the primary and assigned checkouts. Recheck this evidence during preview and locked completion, alongside the existing cursor and ADR digest. Run approved test arguments outside the lock and record the attempt before launching it. Invalidate earlier passes on failure or rework. Keep the run open for corrections.

Record questions, blockers, rework and closure locally. A trusted caller can receive these events after the lock is released. Final success follows verified publication. If delivery fails, the caller can recover the event from the run.

## Consequences

Each verification reads the relevant source trees. Keep output files ignored and checks sequential. Staging or committing code changes requires renewed verification. The coordinator must choose meaningful commands, inspect the actual integrated result and substantiate manual reviews. Passing exit codes cannot prove coverage, UI quality or absence of defects. The project lock cannot prevent unrelated filesystem writes.

See the [verification workflow](../../skills/mini-loop-memory-scrum/references/orchestration.md#verify-the-integrated-goal) and [regression tests](../../tests/test_verification.py).
