#!/usr/bin/env python3
"""Keep a Mini-Loop run and its worker checkpoints in the shared memory repo."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path


MAX_PARTICIPANTS = 100  # One coordinator plus all worker reservations for the run.
PARALLEL_WORKERS = 3
LOCK_RETRY_DELAYS = (0.1, 0.2)
SCRIPTS = Path(__file__).resolve().parent
FINISHED = {"accepted", "cancelled"}


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identifier(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", value):
        raise argparse.ArgumentTypeError("use 1–80 letters, digits, hyphens or underscores")
    return value


def nonempty(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("provide nonempty text")
    return value


def resolve(checkout):
    identity = subprocess.check_output(
        [str(SCRIPTS / "resolve-project.sh"), checkout], text=True
    )
    return dict(line.split("=", 1) for line in identity.splitlines())


def memory_path(identity, run_id):
    root = Path(identity["mlms_root"])
    app = Path(identity["application_root"])
    embedded = root == app / ".mlms"
    git_root = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "--show-toplevel"], text=True
    ).rstrip("\n")
    require((app if embedded else root) == Path(git_root).resolve()
            and not root.is_symlink() and (root / "projectBrief.md").is_file(),
            "initialize project memory first")
    state_path = root / "orchestration" / run_id / "run.json"
    require(state_path.resolve() == state_path, "orchestration state must not be a symlink")
    return state_path


def safe(path):
    require(not path.is_symlink() and path.resolve() == path, f"unsafe memory path: {path}")
    return path


def open_subgoal(app, scratch, state, args):
    require(state["phase"] == "running", "cannot open a subgoal in a paused or completed run")
    require(args.id.lower() not in {"decisions", "consolidated"}, "reserved subgoal name")
    contexts = state.setdefault("subgoals", {})
    require(args.id.casefold() not in {key.casefold() for key in contexts}, "duplicate subgoal ID")
    assignment = resolve(args.worktree)
    require(assignment["application_root"] == str(app), "worktree belongs to another repository")
    folder = Path(args.id)
    parent = state["goal"]
    if args.parent:
        require(args.parent in contexts, "unknown parent subgoal")
        folder = Path(contexts[args.parent]["folder"]) / "subgoals" / args.id
        require(len(folder.parts) <= 5, "subgoal nesting limit reached")
        parent = contexts[args.parent]["goal"]
    target = safe(scratch / folder)
    record_path = safe(target / "subgoal.md")
    selected = subprocess.check_output([str(SCRIPTS / "select-context.sh"), args.worktree], text=True)
    current = dict(line.split("=", 1) for line in selected.splitlines())
    if current["subgoal_id"]:
        active = Path(current["context_root"])
        require(active == target or (args.parent and active == target.parent.parent),
                "worktree already assigned to an active subgoal")
    record = (f"# Subgoal {args.id}\n## Status\nactive\n## Git Assignment\n"
              f"- Application repository: {app}\n- Branch: {assignment['branch']}\n"
              f"- Worktree: {assignment['worktree_root']}\n- Relevant commits: none\n"
              f"## Parent Goal\n{parent}\n## Goal\n{args.goal}\n"
              "## Acceptance Criteria\n\n## Handoff to Parent\n")
    safe(scratch / "consolidated").mkdir(parents=True, exist_ok=True)
    # A crash can leave the generated record on disk before the run cursor advances.
    if record_path.exists():
        require(record_path.read_bytes() == record.encode(), "existing subgoal context differs")
    elif target.exists():
        require(all(p.name == "decisions" for p in target.iterdir()), "unexpected subgoal files")
    safe(target / "decisions").mkdir(parents=True, exist_ok=True)
    if not record_path.exists():
        write_atomic(record_path, record)
    contexts[args.id] = {"folder": str(folder), "goal": args.goal}
    return {"context_root": str(target), "subgoal_id": args.id}


def snapshot(scratch, state):
    files = {}
    folders = [scratch / "consolidated"]
    for context in state["subgoals"].values():
        folder = safe(scratch / context["folder"])
        require(scratch in folder.parents, "invalid subgoal path")
        record = safe(folder / "subgoal.md")
        files[str(record.relative_to(scratch))] = record.read_bytes().decode()
        folders.append(folder / "decisions")
    for directory in folders:
        for proposal in safe(directory).iterdir():
            require(proposal.name != "subgoal.md" and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}\.md", proposal.name)
                    and safe(proposal).is_file(), f"unexpected ADR file: {proposal}")
            files[str(proposal.relative_to(scratch))] = proposal.read_bytes().decode()
    return files


def digest(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def inspect_publication(app, files):
    counts = {"subgoals": 0, "completed_subgoals": 0, "proposals": 0, "consolidated": 0}
    if not files:
        return {}, counts, []
    decisions = safe(app / ".mlms" / "decisions")
    require(not decisions.exists() or decisions.is_dir(), "invalid decisions directory")
    require(not (decisions / ".git").exists() and not (decisions / ".git").is_symlink(),
            "decisions must belong to the application repository")
    proposals, covered, approved = set(), set(), {}
    blockers = []
    for name, content in sorted(files.items()):
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts, "invalid archived path")
        if relative.name == "subgoal.md":
            counts["subgoals"] += 1
            if content.splitlines()[1:3] == ["## Status", "completed"]:
                counts["completed_subgoals"] += 1
            else:
                blockers.append(f"unfinished subgoal: {name}")
        elif relative.parent.name == "decisions":
            if not content.strip():
                blockers.append(f"empty proposal: {name}")
            proposals.add(f"{relative.parent.parent.name}/{relative.name}")
        else:
            counts["consolidated"] += 1
            header, _, body = content.partition("\n")
            if (relative.parent != Path("consolidated") or not header.startswith("Sources: ")
                    or not body.strip()):
                blockers.append(f"invalid consolidated ADR: {name}")
                continue
            for item in header[len("Sources: "):].split(","):
                source = item.strip()
                if source in covered:
                    blockers.append(f"proposal assigned twice: {source}")
                covered.add(source)
            target = safe(decisions / relative.name)
            if target.exists():
                if not target.is_file() or target.read_bytes() != body.encode():
                    blockers.append(f"conflict with existing ADR: {target}")
            else:
                tracked = subprocess.check_output(
                    ["git", "-C", app, "ls-files", "--", target.relative_to(app)])
                if tracked:
                    blockers.append(f"tracked ADR missing from working tree: {target}")
            ignored = subprocess.run(
                ["git", "-C", app, "check-ignore", "-q", "--", target.relative_to(app)])
            if ignored.returncode != 1:
                blockers.append(f"ADR must be trackable in Git: {target}")
            approved[target] = body
    counts["proposals"] = len(proposals)
    blockers.extend(f"missing ADR source: {name}" for name in sorted(proposals - covered))
    blockers.extend(f"unknown ADR source: {name}" for name in sorted(covered - proposals))
    return approved, counts, blockers


def check_publication(app, files):
    approved, _, blockers = inspect_publication(app, files)
    require(not blockers, "\n".join(blockers))
    return approved


def unaccepted_workers(state):
    return [f"worker {name}: {worker['status']}" for name, worker in state.get("workers", {}).items()
            if worker["status"] != "accepted"]


def preflight(app, scratch, state):
    blockers = unaccepted_workers(state)
    if state["phase"] != "running":
        blockers.append(f"run is {state['phase']}")
    if "branch" in state and resolve(app)["branch"] != state["branch"]:
        blockers.append("return to the original coordinator branch before updating this run")
    counts = None
    if state["phase"] != "complete":
        runtime = subprocess.run([SCRIPTS / "mlms-lock.sh", app, "--check-runtime"],
                                 capture_output=True, text=True)
        if runtime.returncode:
            blockers.append(runtime.stderr.strip() or "cannot verify Git runtime settings")
        try:
            files = snapshot(scratch, state) if state.get("subgoals") else {}
            _, counts, issues = inspect_publication(app, files)
            blockers.extend(issues)
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            blockers.append(str(error))
    return {"run": state["run"], "phase": state["phase"], "ready": not blockers,
            "counts": counts, "blockers": blockers}


def publish(app, scratch, files):
    # The canonical record already references the full reviewed snapshot. Replaying
    # after any interruption must neither replace a decision nor delete a new draft.
    approved = check_publication(app, files)
    cleanup = []
    directories = {safe(scratch / "consolidated")}
    for name, content in files.items():
        source = safe(scratch / name)
        if source.exists():
            require(source.is_file() and source.read_bytes() == content.encode(),
                    f"changed after review: {source}")
            cleanup.append(source)
        directories.update(parent for parent in source.parents if app in parent.parents)
        if source.name == "subgoal.md" and source.parent.name != "decisions":
            directories.add(safe(source.parent / "decisions"))
    for target, content in approved.items():
        if target.exists():
            require(target.read_bytes() == content.encode(), f"conflicting ADR: {target}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=app / ".mlms" / "orchestration") as temp:
            temp.write(content.encode())
            temp.flush()
            os.fsync(temp.fileno())
            os.link(temp.name, target)  # Atomic create, never replace.
    for target, content in approved.items():
        require(safe(target).read_bytes() == content.encode(), f"ADR verification failed: {target}")
    for source in cleanup:
        require(safe(source).read_bytes() == files[str(source.relative_to(scratch))].encode(),
                f"changed during publication: {source}")
        source.unlink()
    for directory in sorted(directories, key=lambda item: len(item.parts), reverse=True):
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()


def save(path, state):
    write_atomic(path, json.dumps(state, ensure_ascii=False, indent=2) + "\n")


def write_atomic(path, content):
    require(path.resolve() == path, "orchestration files must not be symlinks")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as partial:
        try:
            partial.write(content)
            partial.close()
            Path(partial.name).replace(path)
        finally:
            Path(partial.name).unlink(missing_ok=True)


def running(state):
    return [record for record in state["workers"].values() if record["status"] == "running"]


def read_state(path):
    require(path.resolve() == path, "orchestration files must not be symlinks")
    return json.loads(path.read_text(encoding="utf-8"))


def worker_archive(path, worker_id):
    return path.parent / "archive" / "workers" / f"{identifier(worker_id)}.json"


def archive_terminal_work(path, state):
    if state.get("archived"):
        return state

    for worker_id, worker in state["workers"].items():
        if worker["status"] not in FINISHED or worker.get("archived"):
            continue
        save(worker_archive(path, worker_id), worker)
        keep = ("goal", "status", "backend", "host", "handle", "updated", "revision", "ticket")
        state["workers"][worker_id] = {
            **{key: worker[key] for key in keep if key in worker}, "archived": True,
        }

    if state["phase"] != "complete":
        return state

    archive = path.parent / "archive"
    save(archive / "run.json", state)
    lines = ["# " + state["run"], "", "Goal: " + state["goal"], "",
             "Result: " + state["result"], ""]
    if "verification" in state:
        lines.extend(["Coordinator evidence: " + state["verification"], ""])
    lines.extend(["Open items: " + state.get("remaining", "See result."), "", "## Decisions"])
    for decision in state["decisions"]:
        lines.append(f'- {decision["question"]} → {decision["answer"]}')
    if not state["decisions"]:
        lines.append("- None recorded.")
    write_atomic(archive / "summary.md", "\n".join(lines) + "\n")
    # Keep the run ID, cursor and participant count available without loading its archive.
    keep = ("run", "goal", "phase", "epoch", "revision", "result", "verification", "remaining",
            "branch", "success", "publication_pending", "review")
    return {**{key: state[key] for key in keep if key in state}, "archived": True,
            "chats_counted": 1 + len(state["workers"])}


def status_view(path, state, args):
    revision = state.get("revision", 0)
    workers = state.get("workers", {})
    # Keep the existing count keys for status readers and archived runs.
    counts = {"chat_limit": MAX_PARTICIPANTS, "parallel_workers": PARALLEL_WORKERS,
              "chats_counted": state.get("chats_counted", 1 + len(workers))}
    if args.full or args.worker:
        if state.get("archived"):
            state = read_state(path.parent / "archive" / "run.json")
        workers = state["workers"]
        if args.worker:
            require(args.worker in workers, "unknown worker")
            workers = {args.worker: workers[args.worker]}
        details = {key: read_state(worker_archive(path, key)) if worker.get("archived") else worker
                   for key, worker in workers.items()}
        if args.worker:
            return details[args.worker]
        return {**counts, **state, "cursor": revision, "workers": details}

    if args.since is not None:
        require(0 <= args.since <= revision, "cursor is outside this run's revision range")
        if state.get("archived") and args.since < revision:
            workers = read_state(path.parent / "archive" / "run.json")["workers"]
    result = {**counts, "run": state["run"], "phase": state["phase"],
              "epoch": state["epoch"], "cursor": revision, "workers": {}}
    for field in ("question", "result", "verification", "remaining", "success", "publication_pending"):
        if field in state:
            result[field] = state[field]
    if state["phase"] == "complete":
        result["archive_summary"] = "archive/summary.md" if state.get("archived") else None
        if state.get("archived") and "remaining" not in result:
            result["remaining"] = read_state(path.parent / "archive" / "run.json").get("remaining")
    for key, worker in workers.items():
        if args.since is None:
            if worker["status"] in FINISHED:
                continue
        elif worker.get("revision", 0) <= args.since:
            continue
        fields = ("goal", "status", "ticket", "revision", "updated", "backend", "host", "handle",
                  "interruption")
        row = {field: worker[field] for field in fields if field in worker}
        if worker.get("checkpoints"):
            row["checkpoint"] = worker["checkpoints"][-1]
        if worker.get("archived"):
            row["archived"] = True
        result["workers"][key] = row
    return result


def read_checkpoint():
    checkpoint = json.load(sys.stdin)
    fields = ("summary", "evidence", "progress", "next", "blocker")
    require(isinstance(checkpoint, dict), "checkpoint must be a JSON object")
    for field in fields:
        require(isinstance(checkpoint.get(field), str) and len(checkpoint[field]) <= 2000,
                f"checkpoint field {field} must be text of at most 2000 characters")
    for field in ("summary", "progress", "next"):
        require(checkpoint[field].strip(), f"checkpoint field {field} cannot be blank")
    return {field: checkpoint[field] for field in fields}


def transition(state, args):
    require(state["phase"] != "complete", "this run is complete")
    command = args.command
    workers = state["workers"]

    if command == "reserve":
        require(state["phase"] == "running", "dispatch paused")
        require(args.worker not in workers, "worker already reserved")
        require(1 + len(workers) < MAX_PARTICIPANTS, "participant limit reached for this run")
        workers[args.worker] = {"goal": args.goal, "status": "reserved",
                                "updated": timestamp(), "ticket": 0}
        return workers[args.worker]

    if command == "pause":
        require(state["phase"] == "running", "pause already requested")
        require(args.epoch == state["epoch"], "pause epoch is out of date")
        state.update(phase="paused", question=args.question, paused_at=timestamp())
        return {"awaiting_checkpoint": [key for key, record in workers.items()
                 if record["status"] in {"running", "reserved"}]}

    if command == "resume":
        require(state["phase"] == "paused", "run is not paused")
        require(args.epoch == state["epoch"], "resume epoch is out of date")
        require(not running(state) and not any(w["status"] == "reserved" for w in workers.values()),
                "wait for running workers and pending worker setup to settle")
        state["decisions"].append({"question": state.pop("question"),
                                   "paused_at": state.pop("paused_at"),
                                   "answer": args.decision, "at": timestamp()})
        state.update(phase="running", epoch=state["epoch"] + 1)
        return {"epoch": state["epoch"]}

    if command == "complete":
        require(state["phase"] == "running", "resolve the pause first")
        require(args.cursor == state.get("revision", 0), "run changed since completion was reviewed")
        require(all(record["status"] in FINISHED for record in workers.values()),
                "settle all workers before completing the run")
        if any(record["status"] == "cancelled" for record in workers.values()):
            require(args.remaining is not None, "review cancelled work and explicitly record remaining items")
        state.update(phase="complete", result=args.result, verification=args.evidence,
                     remaining=args.remaining or "None recorded.")
        return {"phase": state["phase"]}

    require(args.worker in workers, "unknown worker")
    worker = workers[args.worker]
    status = worker["status"]
    if command == "bind":
        require(status == "reserved", "worker is not awaiting a runtime binding")
        identity = (args.backend, args.host, args.handle)
        require(all((record.get("backend"), record.get("host"), record.get("handle")) != identity
                    for record in workers.values()), "runtime session already bound")
        worker.update(backend=args.backend, host=args.host, handle=args.handle, status="ready")
    elif command == "begin":
        require(state["phase"] == "running" and args.epoch == state["epoch"],
                "dispatch paused or work order is out of date")
        require(args.previous_ticket == worker["ticket"], "work order ticket is out of date")
        require(status in {"ready", "idle", "blocked", "interrupted"},
                "worker cannot start another slice")
        require(len(running(state)) < PARALLEL_WORKERS, "parallel worker limit reached")
        worker.update(status="running", ticket=worker["ticket"] + 1, started=timestamp())
    elif command in {"guard", "report"}:
        require(status == "running" and worker["ticket"] == args.ticket,
                "worker has no matching active slice")
        if command == "guard":
            require(state["phase"] == "running", "pause requested: report and stop")
            return {"allowed": True, "ticket": args.ticket}
        checkpoint = read_checkpoint()
        if args.outcome == "candidate":
            require(checkpoint["evidence"].strip(), "a completion candidate needs evidence")
        if args.outcome == "blocked":
            require(checkpoint["blocker"].strip(), "a blocked checkpoint needs a reason")
        entry = {"ticket": args.ticket, "at": timestamp(), **checkpoint}
        worker.setdefault("checkpoints", []).append(entry)
        worker["status"] = args.outcome
    elif command == "interrupt":
        require(status == "running" and worker["ticket"] == args.ticket,
                "worker has no matching active slice")
        worker.update(status="interrupted", interruption=args.evidence)
    elif command == "accept":
        require(state["phase"] == "running" and status == "candidate" and worker["ticket"] == args.ticket,
                "accept needs the current candidate ticket and an unpaused run")
        worker.update(status="accepted", review=args.evidence)
    elif command == "rework":
        require(state["phase"] == "running" and status == "candidate" and worker["ticket"] == args.ticket,
                "rework needs the current candidate ticket and an unpaused run")
        worker.update(status="idle", review=args.evidence)
    elif command == "cancel":
        require(status not in FINISHED | {"running"}, "settle active work before cancelling")
        require(args.revision == worker.get("revision", 0), "worker changed since cancellation was planned")
        worker.update(status="cancelled", cancellation=args.evidence)
    worker["updated"] = timestamp()
    return worker


def parse(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout")
    parser.add_argument("run", type=identifier)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("preflight", help="preview success and ADR blockers without changing the run")
    status = commands.add_parser("status")
    view = status.add_mutually_exclusive_group()
    view.add_argument("--since", type=int, metavar="CURSOR")
    view.add_argument("--full", action="store_true")
    view.add_argument("--worker", type=identifier)
    commands.add_parser("clean", help="archive finished work in existing runs")
    commands.add_parser("init").add_argument("goal", type=nonempty)
    pause = commands.add_parser("pause")
    pause.add_argument("epoch", type=int)
    pause.add_argument("question", type=nonempty)
    resume = commands.add_parser("resume")
    resume.add_argument("epoch", type=int)
    resume.add_argument("decision", type=nonempty)
    complete = commands.add_parser("complete", help="close a settled run and record its outcome")
    complete.add_argument("result", type=nonempty)
    complete.add_argument("--cursor", type=int, required=True, help="cursor of the reviewed run snapshot")
    complete.add_argument("--evidence", type=nonempty, required=True, help="coordinator's evidence for the outcome")
    complete.add_argument("--remaining", type=nonempty)
    complete.add_argument("--success", action="store_true", help="publish reviewed ADRs after verified success")
    complete.add_argument("--review", help="subgoal snapshot digest from status --full")
    child = commands.add_parser("subgoal", help="open a temporary subgoal context")
    child.add_argument("id", type=identifier)
    child.add_argument("worktree")
    child.add_argument("goal", type=nonempty)
    child.add_argument("--parent", type=identifier)
    for name in ("reserve", "bind", "begin", "guard", "report", "interrupt",
                 "accept", "rework", "cancel"):
        commands.add_parser(name).add_argument("worker", type=identifier)
    commands.choices["reserve"].add_argument("goal", type=nonempty)
    bind = commands.choices["bind"]
    bind.add_argument("backend", type=nonempty, help="runtime label, such as chat, subagent, or cli")
    bind.add_argument("handle", type=nonempty)
    bind.add_argument("--host", default="local")
    begin = commands.choices["begin"]
    begin.add_argument("epoch", type=int)
    begin.add_argument("previous_ticket", type=int)
    commands.choices["cancel"].add_argument("revision", type=int)
    for name in ("guard", "report", "interrupt", "accept", "rework"):
        commands.choices[name].add_argument("ticket", type=int)
    commands.choices["report"].add_argument("outcome", choices=("idle", "blocked", "candidate"))
    for name in ("interrupt", "accept", "rework", "cancel"):
        commands.choices[name].add_argument("evidence", type=nonempty)
    return parser.parse_args(argv)


def run_with_lock(args, argv):
    # Buffer and validate a report before acquiring the shared lock.
    payload = json.dumps(read_checkpoint()) if args.command == "report" else None
    command = [str(SCRIPTS / "mlms-lock.sh"), args.checkout, "--", sys.executable,
               str(Path(__file__).resolve()), "--locked", *argv]
    for delay in (*LOCK_RETRY_DELAYS, None):
        result = subprocess.run(command, input=payload, text=True, stderr=subprocess.PIPE)
        if result.returncode != 75 or delay is None:
            sys.stderr.write(result.stderr)
            return result.returncode
        time.sleep(delay)


def require_lock_owner(root, embedded):
    lock = root / ".update-lock" if embedded else root.with_name(root.name + ".update-lock")
    owner = lock / "owner"
    require(os.environ.get("MLMS_LOCKED_ROOT") == str(root) and owner.is_file(),
            "internal update requires the MLMS lock")
    # The lock wrapper runs this process directly while holding its directory lock.
    with owner.open(encoding="utf-8") as marker:
        require(marker.readline().strip() == f"pid={os.getppid()}",
                "internal update must be launched by the MLMS lock owner")


def main(argv):
    under_lock = bool(argv and argv[0] == "--locked")
    args = parse(argv[1:] if under_lock else argv)
    read_only = args.command in {"status", "guard", "preflight"}
    identity = resolve(args.checkout)
    path = memory_path(identity, args.run)
    app = Path(identity["application_root"])
    embedded = path.parents[2] == app / ".mlms"
    scratch = app / ".mlms.sup" / args.run
    if under_lock:
        require_lock_owner(path.parents[2], embedded)
    if not under_lock and not read_only:
        return run_with_lock(args, argv)

    if args.command == "init":
        if embedded:
            require(identity["branch"] != "DETACHED", "use a named coordinator branch")
        require(not path.exists(), "run already exists; resume it via status")
        state = {"run": args.run, "goal": args.goal, "phase": "running", "epoch": 1, "revision": 0,
                 "workers": {}, "decisions": []}
        if embedded:
            require(not scratch.exists() and not scratch.is_symlink(), "existing subgoal context")
            state["branch"] = identity["branch"]
        result = {"run": args.run, "phase": "running", "epoch": 1, "cursor": 0}
    else:
        require(path.is_file(), "run does not exist")
        state = read_state(path)
        require(state["run"] == args.run, "run ID differs in case")
        if not read_only and "branch" in state:
            require(embedded and identity["branch"] == state["branch"],
                    "return to the original coordinator branch before updating this run")
        if args.command == "status":
            result = status_view(path, state, args)
            if args.full and state.get("subgoals") and not state.get("archived"):
                result["reviewed_files"] = snapshot(scratch, state)
                result["review"] = digest(result["reviewed_files"])
            if args.full and state.get("archived") and "publication_pending" in state:
                result["publication_pending"] = state["publication_pending"]
        elif args.command == "preflight":
            result = preflight(app, scratch, state)
        elif args.command == "clean":
            result = {"phase": state["phase"]}
        else:
            if args.command == "subgoal":
                require(embedded, "temporary contexts require in-repo memory")
                result = open_subgoal(app, scratch, state, args)
            else:
                result = transition(state, args)
            if args.command == "complete" and args.success:
                require(not args.remaining and not unaccepted_workers(state),
                        "success requires accepted work and no remaining items")
                state["success"] = True
                if state.get("subgoals"):
                    files = snapshot(scratch, state)
                    require(args.review == digest(files), "review the current subgoals with status --full")
                    check_publication(app, files)
                    state.update(publication_pending=True, reviewed_files=files, review=args.review)
            if not read_only:
                state["revision"] = state.get("revision", 0) + 1
                if hasattr(args, "worker"):
                    worker = state["workers"][args.worker]
                    worker["revision"] = state["revision"]
                    fields = ("status", "ticket", "revision")
                    result = {"worker": args.worker, **{key: worker[key] for key in fields}}

    if not read_only:
        state = archive_terminal_work(path, state)
        save(path, state)
        if state.get("publication_pending"):
            archive = read_state(path.parent / "archive" / "run.json")
            require(embedded and state.get("success") and state["phase"] == "complete"
                    and archive["run"] == state["run"] and archive["revision"] == state["revision"]
                    and digest(archive["reviewed_files"]) == state["review"],
                    "invalid publication state")
            publish(app, scratch, archive["reviewed_files"])
            state["publication_pending"] = False
            save(path, state)
            result["publication_pending"] = False
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"orchestrate: {error}", file=sys.stderr)
        sys.exit(1)
