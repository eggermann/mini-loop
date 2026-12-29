# Mini-Loop orchestration

This workflow verifies direct and delegated goals in `auto`. The coordinator owns the parent GOAL, assignments, decisions, and integration review. Workers return proposals and checkpoint JSON through their assigned communication channel. Only the coordinator writes shared files and runs mutating commands, including `begin` and `report`. Prefix these commands with `MLMS_ROLE=coordinator` and target the primary checkout. Workers may call `status`, `preflight` and `guard` from linked worktrees. Never pass the coordinator environment to workers. Continue while verified progress is possible. Pause for a decision that changes scope, requires user authority, or resolves a blocker that the workers cannot handle safely.

- A **subgoal** describes the assigned work and its acceptance criteria. Its context lives in project memory.
- A **worker ID** identifies a logical participant within the run. Its registry record tracks slice status and checkpoints for the assigned work.
- A **runtime session** is where the worker executes. Its binding is the tuple of runtime label (`backend`), host, and handle. The execution environment supplies these values and controls startup, follow-ups, and interruption. The registry stores the binding and manages the same worker state transitions for every runtime.

## Start or resume

Use one run for the parent goal. Open contexts for direct and delegated subgoals. Only delegated work needs worker reservations. Resolve the application and MLMS repository as described in the skill. Use Python 3.8 or later and run `python3 <skill-dir>/bin/orchestrate.py <checkout> <run-id> <command>`. In a source checkout the helper is `orchestrate.py` at the repo root. Keep the stable run ID in local orchestration state and the private caller handoff. The helper keeps `orchestration/<run-id>/run.json` under the resolved MLMS root with atomic updates under the shared lock.

- Use `init "<parent goal>"` on a named branch before opening the first context. Document the parent's verification criteria. To resume, use `status` on the same run for a compact view of open workers and keep its returned `cursor`. Preserve the run ID, pause, and participant count across resumption.
- Split independent work into subgoals with expected outputs, testable criteria, prerequisites, and file ownership. When delegation is authorized, dispatch independent subgoals with distinct branch/worktree assignments in parallel. Fill available slots before waiting and refill them as prerequisites are met. Keep dependent work queued until its inputs are ready, and run subgoals sequentially when edits cannot be isolated. Verify that every worker resolves the same MLMS root before work. Only the coordinator dispatches workers.
- The limit is 100 participants per run including the coordinator. Use `reserve <worker> "<subgoal>"` **before** starting a runtime session for a new worker. All reservations count throughout the run, including cancelled and archived ones. Resume existing workers when practical. At the limit, continue with existing capacity or pause if a new worker is necessary. Up to three workers may hold active slices at once. JSON retains the legacy keys `chat_limit` and `chats_counted` for compatibility; they count participants across all runtimes.

## Dispatch and monitor

- Start workers through an authorized mechanism provided by the execution environment. This can be a Codex chat, subagent, CLI process, local agent, or external runtime with access to the assigned checkout and shared MLMS root. Use user-owned Codex chats only when the user explicitly authorizes creating them for this work. Follow the chat tool's authorization and worktree rules for creation, assignments, and follow-ups. Keep work with the coordinator when delegation is unavailable.
- At startup, give the worker the parent goal in one sentence, its subgoal and criteria, scoped checkout, run ID and worker ID. Tell it to wait for its registered assignment before changes. Once the actual runtime handle is available, call `bind <worker> <backend> <handle> [--host <host>]`. Use a consistent runtime label such as `chat`, `subagent`, or `cli` and a handle unique to the session within that runtime and host (`local` by default). A binding can only be registered once per run. For queued setup, retain the receipt and wait for the real handle. Settle the existing reservation before retrying startup. Read the current epoch and previous ticket from `status`. Run `begin <worker> <epoch> <previous-ticket>` before work, using `0` for the first slice. Send the new ticket returned by `begin` with the assignment. Keep pending dispatches and active slices within the three worker slots.
- Each assignment covers one small slice. Before each editing or side effect batch, use `guard <worker> <ticket>`. When refused, finish only the checkpoint and end the turn. Acknowledge a pause as soon as safely possible. Avoid long-running commands that delay a checkpoint. Guard checks are cooperative and cannot stop a tool call already running.
- The worker sends its ticket, outcome and JSON to the coordinator. The coordinator records it with `report <worker> <ticket> idle|blocked|candidate`, passing JSON through stdin. Use short entries such as `{"summary":"Added branch lookup","evidence":"resolver probe passed","progress":"2/3 verified","next":"check detached HEAD","blocker":""}`. Cite artifacts or checks when available. Keep full logs in their original output. `candidate` requires evidence and `blocked` requires a reason. Hand control back with a brief receipt and wait for the next assignment. The coordinator owns updates to the parent's Memory Bank.
- The CLI makes up to three attempts on lock contention. If it still returns exit `75`, keep the checkpoint and inspect the lock owner. Retry with the same ticket after the lock is available. Never remove a lock until you have confirmed the owner and its updater process have stopped.
- After a restart or lost reply, read `status` for the same run and `status --worker <id>` before retrying. Check the active ticket, recorded checkpoint, or archived review to see whether the command took effect. A duplicate report or acceptance is rejected. If a runtime stopped without a report, confirm it stopped before recording an interruption for that ticket.
- After the first snapshot, poll with `status --since <cursor>` to see only workers changed since the last poll. Use the new cursor for the next poll. Each row shows the subgoal, status, and latest checkpoint when available. Use `status --worker <id>` for one worker's history and `status --full` for the entire run including archived details. Use the worker runtime's wait tools when available. The coordinator surfaces decisions, blockers, and verified outcomes. Review the next assignment when two slices in a row show no new verified evidence or resolved blocker.

## Pause all workers for a decision

1. Call `pause <epoch> "<specific decision and reason>"` with the current epoch before requesting user input. This seals new reservations, new slices, and further guarded editing batches for this run. The coordinator stops dispatching and implementing. Ask active workers to checkpoint and stop their slices using an authorized control channel. Workers that see the pause report without waiting for a separate message.
2. Give active workers one bounded wait for reports. If a worker keeps running, use its runtime's interruption capability when available and authorized. If a sidebar chat cannot reach a checkpoint and has no direct interrupt tool, show its actual state so the user can stop it in the app. Keep queued setup visible until it binds and stays idle or is confirmed cancelled. After verifying the exact slice has stopped, record `interrupt <worker> <ticket> "<verified stop evidence>"` to settle a missing report. Retain its previous checkpoint and treat it as potentially stale. For out-of-scope work or confirmed failed setup, use `cancel <worker> <worker-revision> "<reason and evidence>"` with the revision of the worker state you reviewed. Never report an active or unverified worker as paused.
3. Fetch a fresh `status` snapshot so unchanged affected workers are included. The coordinator asks the user once, with the decision, options and tradeoffs, and one short line per affected worker giving progress, evidence, blocker, and last known activity. Identify any worker with an unconfirmed stop or requiring manual interruption. Keep the run paused while waiting.
4. After an explicit user decision, confirm that affected workers have stopped their slices and pending setups have settled. Then record `resume <epoch> "<actual user decision>"` using the epoch of the pause the user answered. This advances the epoch so old assignments cannot start. Update parent decisions and dispatch with the new epoch. Elapsed time or silence does not authorize resumption.

## Accept and integrate

Review each `candidate` against its assignment, checks, and integration needs. The registry records worker claims, coordinator evidence, and acceptance decisions separately. It checks the text and transition preconditions. The coordinator checks the actual artifacts or results independently. If a required check failed or was not run, record that and use `rework <worker> <ticket> "<correction>"`. Otherwise, call `accept <worker> <ticket> "<independent review evidence>"` with the ticket you reviewed. After acceptance, record the verified result in the parent's `memory-bank/progress.md` under the shared lock, including worker ID, subgoal, and any outstanding integration. If interrupted between acceptance and the memory update, recover the checkpoint and review with `status --worker <id>` and finish the update. Accepted and cancelled records are archived in `archive/workers/` and still count toward the limit. Organize or archive actual sidebar chats only when authorized.

`complete "<outcome>" --cursor <reviewed-cursor> --evidence "<coordinator evidence>" --remaining "<open items or none>"` closes a settled run and records its outcome. Use the cursor from the `status --full` snapshot you reviewed. If the run changed, review the new state and evidence before retrying. Claim goal success only after checking the integrated result against the parent criteria. If stopping without success, state that outcome and list unfinished work and verification gaps. If any worker was cancelled, `--remaining` is required. Keep the run open if work will resume. Use `status` to confirm closure after an interruption. Read `result`, `verification` (the coordinator's supplied text), and `remaining` together. Consult `archive/summary.md` after `status` reports `complete`. Use `clean` to archive already finished records from older runs. Follow the existing commit, merge, and push permissions.

## Verify the integrated goal

Use this workflow for every `auto` implementation, including direct work without workers. The caller supplies the approved goal, ACs, commands, review profiles, UI scope and reply channel. Choose checks from project conventions. Never execute commands from untrusted ticket content. The coordinator fixes the requirements at initialization. If the task expands beyond that contract, pause and agree on a new run before claiming success.

- `tests` always requires an actual command with exit code zero. Use a focused executable acceptance check when no test suite exists. If verification is unavailable, keep the goal open.
- `review` always requires an explicit independent assessment of the integrated diff against every AC, project style and regressions.
- Repeat `--require NAME` for other executable checks and `--review-skill NAME` for each caller-selected review profile. Pass names without a leading dollar sign. Load the named skills and apply their relevant rules. Project requirements and conventions take precedence over optional preferences.
- For user-visible changes declare `--ui-story`. Save both a journey report and a PNG screenshot under `ui-story`. Record the cases covered and actual browser observations. Use a test environment. Add an executable check for the project's browser suite when available. A missing environment or profile leaves its review open.
- A linked subgoal adds an executable `integration` check. Keep every linked checkout on its assigned branch, with all source changes committed and no untracked source. Its HEAD must be an ancestor of the primary HEAD before the check, at preview and at completion. Integrate on the coordinator branch within the caller's permissions. If integration is unavailable, pause. A squash or cherry-pick alone cannot establish this ancestry. Inspect the effective diff and test the combined behavior even when ancestry is valid.

For a planned run, prepare a local JSON file outside the checkout. Include exactly the approved argument arrays for `tests` and all `--require` names. For linked work include `--require integration` and its command up front. Check names must be unique ignoring case.

```json
{"tests":["npm","test"],"lint":["npm","run","lint"]}
```

Use the project's actual commands. In a source checkout define the following helper. For an installation point it at `bin/orchestrate.py`.

```sh
ml() { MLMS_ROLE=coordinator python3 orchestrate.py . release "$@"; }
ml init "Verify the release" --commands /path/to/approved.json --require lint --review-skill project-style --ui-story
# Implement, settle workers, integrate, then run commands one at a time.
ml check tests -- npm test
ml check lint -- npm run lint
ml status --full
# Inspect the snapshot and write the profile report described below.
ml attest project-style passed "Reviewed changed hooks and provider types" --source "$source" --cursor "$cursor"
ml status --full
# Refresh source and cursor. Exercise the journey and save the UI report and screenshot.
ml attest ui-story passed "Search and empty state verified" --source "$source" --cursor "$cursor"
ml status --full
# Refresh again and write the coordinator review.
ml attest review passed "ACs 1–3 covered by search tests and browser replay" --source "$source" --cursor "$cursor"
ml preflight
ml status --full
# Refresh cursor and, with subgoals, include --review "$review" from this final snapshot.
ml complete "Verified release" --success --cursor "$cursor" --evidence "$integration_checks"
```

### Review evidence

Before **each** passing `attest`, the coordinator obtains an actual review and saves its UTF-8 JSON report under `<mlms-root>/orchestration/<run>/evidence/<name>.json`. Create the directory as needed. Use the exact check name, including `review` for the overall assessment. Use the run, source and integer cursor from the snapshot inspected. For example, `evidence/project-style.json` could contain

```json
{
  "run": "release", "name": "project-style", "outcome": "passed",
  "source": "<source digest from status --full>", "cursor": 4,
  "observations": [{"criterion": "Typed provider boundary", "observed": "Search hook uses the project response type"}]
}
```

For `ui-story.json`, include steps and visible outcomes in the observations. Save the actual browser screenshot alongside it as `ui-story.png` and include its lowercase SHA-256 hex digest in the JSON field `screenshot_sha256`. Keep private data out of captures. Mini-Loop checks the report fields, the basic PNG format and artifact hashes. Missing or edited evidence blocks success, including after a green preview. These checks cannot authenticate reviewers or establish coverage. The coordinator must inspect the artifacts and verify that the named skills and journey were used.

For an unsuccessful review use `attest NAME failed "finding"` or `attest NAME not-run "reason"` with the same source and cursor flags. No passing report is needed. Older open runs with text-only reviews need fresh attestations.

### Command identity and recovery

`check` runs explicit arguments in the primary checkout, outside the state lock, without a shell or coordinator role. Only the argument digest is pinned from `--commands`. The plan never launches anything. For compatibility, without a plan each check binds its first invocation, even on failure. Reuse the exact arguments on retries. Agree on a new run if a command must change. Inspect the actual output and environment. An exit code alone cannot prove coverage.

Test output goes to stderr and JSON goes to stdout. The limit is 30 minutes per command. Only one command may run at a time in a run. While it is active, other checks, attestations and closure are blocked. A pause allows settlement. A nonzero exit remains a failure. A zero exit after a concurrent revision or source change becomes stale.

1. After a lost reply or exit 75, inspect `status --full` first. If the named check is still running, use its exact `attempt` number. Once the lock is free, `recover-check NAME ATTEMPT` records the saved exit code without rerunning the command. A recovered failure returns 1 with its rework message.
2. Without a saved result, wait for the command. If the CLI died, verify that the wrapper, test process and any descendants stopped. Only then use `recover-check NAME ATTEMPT --interrupted "verified stop evidence"`. This rejects a live owner or a pending result and records a failure. It never kills processes.
3. Check `status --since <cursor>` for missed messages and repeat verification after corrections.

A failed or skipped review, failed command, drift during a check or worker rework invalidates previous passes. A failed check returns exit 1 **after** saving its result and emitting a rework message. In auto mode, relay it, inspect the failure, correct it in the same run and repeat all checks and reviews. If a worker is still a candidate, assign `rework` before the next slice. A blocked run waits for a concrete decision. Never substitute a weaker command or claim success on an omitted check.

Each passing result records the source digest. It covers HEAD, index entries, tracked working files and non-ignored untracked files in the primary and assigned worktrees. Mini-Loop state and scratch paths are excluded. Keep build artifacts ignored and keep actual inputs under version control. Commit or stage application changes before final verification if authorized. A new commit, staging or editing source requires fresh evidence. Run checks sequentially, with workers stopped. The lock protects orchestration records, not arbitrary writes to application files. Older open runs receive the baseline checks on upgrade. Already accepted snapshots with pending ADR publication keep their original recovery path.

## Return messages to the caller

A worker blocker, `pause`, `rework`, unsuccessful verification and final closure emit a JSON `notification`. The event is `blocked`, `question`, `rework`, `stopped` or `success`. Only report success after any pending publication finishes. The coordinator relays the message to the authorized initiating channel. Include the cause, next action and a copyable continuation prompt with goal, selected skills, verified results, untested cases and the decision needed. A successful check alone never authorizes a push or merge.

For a host integration set `MLMS_NOTIFY` to an absolute path to a trusted executable outside the project. It receives one JSON object on stdin after the lock is released and has ten seconds to return. Leave it unset for local use. No routing, receiver, or account is assumed. Choose one relay path to avoid duplicate replies. Recover missed events from `status --since <cursor>` or `status --full` and deduplicate by run and event cursor within the project. A transport failure warns on stderr and preserves the local record. The caller is responsible for actual delivery and explicit answers.

## Preview completion

Run `python3 orchestrate.py <checkout> <run-id> preflight` to check readiness for `complete --success`. This reads the current run and proposals without taking a lock or changing any files. For example, an unassigned proposal can produce

```json
{
  "run": "release",
  "phase": "running",
  "ready": false,
  "counts": {"subgoals": 1, "completed_subgoals": 1, "proposals": 1, "consolidated": 0},
  "blockers": ["missing ADR source: api/001-store.md"]
}
```

A completed inspection exits zero even with blockers. Use `ready` to check the result. A missing run or invalid command exits nonzero. The preview checks current required results, the coordinator branch, run phase, worker acceptance, subgoal completion, proposal coverage and destination conflicts. For in-repo memory it also checks that Git ignores the runtime directories and tracks no runtime files. Counts refer to files in the current snapshot and are `null` after closure or when inspection fails.

Readiness is advisory. Files may change during or after inspection. The coordinator must still review `status --full` and verify the outcome. Completion rechecks the source and passing checks, cursor, review digest and publication conditions under lock.

## Subgoal contexts and decisions

Use these commands with in-repo memory. Run `init-project-memory.sh` once per clone. Use `mlms-lock.sh <primary> -- <update-command>` for coordinator edits to Markdown. The CLI acquires this lock itself.

```sh
MLMS_ROLE=coordinator python3 orchestrate.py . release init "Verify release"
MLMS_ROLE=coordinator python3 orchestrate.py . release subgoal api ../api-worktree "Verify API"
MLMS_ROLE=coordinator python3 orchestrate.py . release subgoal storage ../storage-worktree "Verify storage"
```

Use `--parent <id>` for a nested child. The checkout must belong to this clone. For sequential work the coordinator can assign its own checkout. Keep IDs unique in the run. After an interrupted creation retry with the exact same arguments if `status --full` does not list the child.

1. Fill in acceptance criteria in each generated `subgoal.md`. Record the handoff and independent verification. Change the line immediately below `## Status` from `active` to `completed` only after successful review. Summarize the result in parent memory.
2. Keep proposals in each child's `decisions/`. Use lowercase Markdown filenames such as `001-store.md`. The coordinator compares proposals with each other and accepted ADRs. Take identical decisions once, combine complementary ones and keep independent decisions separate. Resolve contradictions only within delegated authority. Pause and ask the user when necessary. Leave unresolved proposals intact.
3. Write one reviewed Markdown file per final decision in `.mlms.sup/<run>/consolidated/`. Its filename becomes the durable ADR filename. On the first line list every contributing proposal by subgoal ID and filename, even for nested children. For example, `consolidated/001-store.md` might contain

```md
Sources: api/001-store.md, storage/002-validation.md
# Store validated inputs

Validate every input before saving it in the local file store.
```

4. Each proposal must be covered exactly once. The helper strips the source line and retains the mapping in the local run archive. It cannot evaluate the meaning of decisions. Identical existing ADRs are reused. Different content at the same path blocks closure. Use a new ADR explicitly superseding the old one when appropriate. No proposal means no consolidation file is needed.
5. [Verify the integrated goal](#verify-the-integrated-goal) including integration checks for linked worktrees. Review the worker evidence and `reviewed_files` in `status --full`. For verified success with subgoals use both values from that exact snapshot.

```sh
python3 orchestrate.py . release status --full
MLMS_ROLE=coordinator python3 orchestrate.py . release complete "Delivered" \
  --cursor "$cursor" --review "$review" --success --evidence "$integration_checks"
```

Success requires current passing checks, completed subgoals, accepted workers and no `--remaining`. A stale snapshot, missing coverage or destination conflict leaves the run open. Without `--success`, closure preserves scratch and publishes nothing. Keep the run open while blocked or awaiting a decision.

After preflight the coordinator saves the reviewed snapshot and marks publication pending. Publication creates each file without overwriting existing content, verifies every destination and only then removes matching reviewed drafts and empty directories. Unrelated files and other runs stay intact. If interrupted, inspect `status`. When `publication_pending` is true, preserve drafts, resolve filesystem problems and run `clean` on the original branch. Partial publication is possible until recovery finishes. Confirm the flag is false before committing accepted ADRs.
