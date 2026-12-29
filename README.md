# Mini Loop Memory Scrum

Mini-Loop is a Codex skill and shell toolkit for GOAL-driven planning, implementation, review, retrospective, and durable project memory.

## Where memory lives

The primary application checkout owns two directories. Every linked worktree resolves to the same physical paths.

- `.mlms/` contains the versioned project brief, memory bank and accepted `decisions/*.md`. Active runs, tickets, archives, counters and the update lock stay local under this directory.
- `.mlms.sup/<run>/<subgoal>/` holds a temporary `subgoal.md` and proposed `decisions/*.md`. Each subgoal has its own folder, including those handled directly by the coordinator.

Only the coordinator sets `MLMS_ROLE=coordinator` and runs updates against the primary checkout. Workers use read-only commands and return checkpoints and proposals to the coordinator. Keep worker environments free of the coordinator setting. The lock serializes cooperating helpers within a clone. It cannot prevent direct filesystem edits, coordinate independent clones or detect contradictory decisions under different names. Review those during integration.

## Create Project Package

```sh
sh create.sh mini-loop-package
```

The generated package includes skill, runtime helpers, templates, and installers.

## Install Skill

Local install:

```sh
sh install-skill.sh
```

No-clone install:

```sh
curl -fsSL https://raw.githubusercontent.com/eggermann/mini-loop/main/install-from-github.sh | sh
```

Both install `SKILL.md`, runtime helpers, and templates into:

```sh
${CODEX_HOME:-$HOME/.codex}/skills/mini-loop-memory-scrum
```

Restart Codex after installation.

For another branch/fork, pass its raw base URL:

```sh
sh install-from-github.sh https://raw.githubusercontent.com/<owner>/<repo>/<branch>
```

## Initialize Project Memory

Run once per clone from the primary application checkout, including after cloning existing memory.

```sh
MLMS_ROLE=coordinator /path/to/mini-loop/init-project-memory.sh .
```

Initialization appends missing runtime exclusions to the project `.gitignore` and to Git's local `info/exclude`. It preserves existing templates. Include the reviewed `.gitignore` in the application commit so fresh clones inherit the exclusions. Review warnings about hidden memory files before committing. Review and commit durable files with the application, using explicit paths. Keep the primary checkout on its coordinator branch while a run is active. Branch switches can change tracked memory. Avoid `git clean -x` during runs.

### Existing external memory

An explicit absolute `git config --local mlms.root /path/to/memory` retains the independent repository and its legacy subgoal layout. An existing sibling `.mlms-<app>` without initialized in-repo memory stops automatic initialization to prevent a silent split. To switch between runs, back up the old repository, copy reviewed durable files including `projectBrief.md` into `.mlms/`, unset any external `mlms.root` and initialize. Leave Git metadata, runtime files, old subgoals and history in the backup. The legacy `migrate-project-memory.sh` helper exports to a configured external root only.

## Start a Mini-Loop

```text
Use the mini-loop-memory-scrum skill.
GOAL:
<what we are building, fixing, or improving>
Mode:
auto
```

Modes: `auto` (default), `guided`, `review`, and `init`. `orchestrate` is an alias for `auto`. Autonomous work continues as long as there is a safe next step that can make verifiable progress. The coordinator manages subgoals when needed and pauses for decisions. There is no fixed five-round limit.

### Verify the reviewed code

Every implementation run requires executable tests and an explicit review. The caller supplies additional check names, review skills and any UI story at initialization. Use `init --commands` to pin approved arguments before execution. A linked assignment requires clean worker commits integrated into the coordinator branch. Run checks sequentially. Use `recover-check` to settle an interrupted attempt before retrying. Save a source-bound report per review and a PNG for the UI journey. Repeat verification after corrections. Missing, failed, skipped and stale results block success. See the [CLI example](skills/mini-loop-memory-scrum/references/orchestration.md#verify-the-integrated-goal).

[DOT.dot](DOT.dot) is an optional plain-text caller prompt. Both installers copy it to `references/DOT.dot`. Keep review skill names, required checks and test commands in the target repository's `AGENTS.md` or a file it links to. Keep the skill implementations in their own skills repository. The caller reviews the applicable rules and scripts at the approved revision, then passes the selected options explicitly. Mini-Loop never discovers or runs commands from repository instructions automatically. Mini-Loop has no built-in ticket listener or provider dependency. The caller can [receive notifications](skills/mini-loop-memory-scrum/references/orchestration.md#return-messages-to-the-caller) for questions, rework, blockers and closure.

### Coordinate subgoals across workers

Mini-Loop coordinates work, not chats. A subgoal describes the work, a worker ID identifies its assigned participant within the run, and a runtime handle identifies where the worker runs. The execution environment starts workers through an authorized mechanism such as a Codex chat, subagent, CLI process, local agent, or external runtime. Creating or messaging a separate Codex chat still requires explicit user authorization. Workers need access to their assigned checkout and the same MLMS root.

With `Mode: auto`, independent subgoals run in parallel when delegation and isolated worktrees are available. Dependent work runs in order. The worker registry requires Python 3.8 or later. Each run counts one coordinator and up to 99 worker reservations, with up to three active worker slices at once. The coordinator records verified results in the project memory bank.

`status` shows open workers with their latest checkpoints. Use `status --since <cursor>` for subsequent polls and `status --full` for history. Accepted work and completed runs are archived inside MLMS. Archived workers still count toward the run limit.

A pause blocks new work and asks active workers to checkpoint. If a checkpoint is missing, verify the runtime has stopped the worker before recording an interruption. See the [orchestration workflow](skills/mini-loop-memory-scrum/references/orchestration.md).

For example, the coordinator can open an assigned context with `subgoal api ../api-worktree "Verify API"`. After independent verification, summarize handoffs in the memory bank, mark each child completed and consolidate the proposals. The coordinator combines complementary decisions, keeps independent ones separate and asks for a decision on conflicts outside its authority. Each original proposal must be covered once in `.mlms.sup/<run>/consolidated/`. Use `status --full` and `complete --success` with both the reviewed cursor and the subgoal digest. Identical ADRs are reused. Conflicting content stops closure before publication. Successful publication removes only reviewed temporary files and empty directories. See [the command sequence and recovery steps](skills/mini-loop-memory-scrum/references/orchestration.md#subgoal-contexts-and-decisions).

At closure, read `result`, `verification`, and `remaining` together. A `complete` run has settled worker assignments. Goal success depends on the coordinator's review of the integrated result against the parent criteria.

The workflow supports explicit branch/worktree subgoal assignments. Agents load shared project vision and accepted decisions plus only their assigned subgoal context. `select-context.sh` selects work; `reconcile-subgoal.sh` records merge evidence under lock. Git ancestry can prove a normal merge; branch deletion is not proof and uncertain squash state remains `unknown`. Reconciliation preserves acceptance criteria and leaves completion decisions to the Mini-Loop review.

To reconcile `api` in the `release` run, the coordinator runs the following from the primary checkout.

```sh
MLMS_ROLE=coordinator ./reconcile-subgoal.sh . api main --run release
```

The selector covers nested children within that run. Other runs can reuse `api`. Without `--run` the subgoal ID must be unique across runs. External memory uses the original three arguments.

Use scoped commits for application and memory changes according to their respective permissions. No automatic push or merge occurs. A Git merge alone never completes a parent GOAL.

## Run checks

```sh
sh tests/resolve-project.sh
python3 -B -m unittest discover -s tests
```
