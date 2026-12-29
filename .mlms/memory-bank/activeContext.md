# Active context

## Current goal

Require fresh executable checks, caller-selected review evidence and UI stories for applicable changes. Keep the prompt for DOT separate from the orchestration code.

## Current state

Review the candidate on `codex/verified-auto-review`. The caller selects profiles and provides the authorized return channel. The coordinator verifies linked commits, runs the approved commands sequentially and records reports for the combined result before publishing decisions. Settle interrupted checks before retrying. See [the handoff](../../DOT.dot).

## Handoff

The [two-issue pilot](ticket-2.md) is complete. The larger supervised Factory trial has not started. Integration into main needs a separate decision.
