# Mini-Loop serializes checks and recovers recorded results by attempt

**Status** Proposed for [PR #6](https://github.com/eggermann/mini-loop/pull/6) on 2026-12-27.

## Context

Two invocations of the same command could overlap. A fast retry could replace a running attempt and allow success before the first failure arrived. A pause or a busy state lock could also prevent the coordinator from recording a failure. Retrying the command could then hide the missing result.

## Decision

Reserve one attempt per run under the coordinator lock. Use its monotonically increasing revision as the attempt number. Block other checks, attestations and closure while it runs. Release the lock for the test so workers can report and the coordinator can pause.

Save the exit code in a private atomic receipt before reacquiring the lock. Match run, name, attempt and command digest when recording the result. Remove the receipt after saving state. Use the same transition for normal settlement and explicit recovery. A failure survives a pause. A zero exit after a changed revision or source is stale. Either outcome invalidates earlier passes and emits rework.

If no result exists, require the coordinator to confirm that the process and its children have stopped. Reject interruption while the known owner is alive. Record the interruption as a failure and require fresh verification. Never infer success from disappearance or rerun a command on lock contention.

## Consequences

A long check delays other checks in its run. A stopped process can require manual recovery. A process ID is only a local guard. The coordinator verifies descendants and older runs without owner metadata. The local receipt covers a failed state write after recording the result. A crash before that point leaves an open attempt. A stalled attempt blocks even unsuccessful closure until settled.

See [the command and recovery procedure](../../skills/mini-loop-memory-scrum/references/orchestration.md#command-identity-and-recovery), [verified completion](bind-goal-success-to-verified-source.md) and the [CLI regression tests](../../tests/test_verification.py).
