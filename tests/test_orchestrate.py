"""Exercise the worker registry without an agent runtime or model calls."""

import argparse
import io
import json
import os
import runpy
import signal
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT = json.dumps({"summary": "Slice finished", "evidence": "worker check output",
                         "progress": "ready for review", "next": "review", "blocker": ""})

# Run the real writer under the shared lock and stop at a specific persisted file.
STOP_AFTER_WRITE = """
import os, runpy, sys
script, suffix, *args = sys.argv[1:]
main = runpy.run_path(script)["main"]
original_write = main.__globals__["write_atomic"]
def stop_after_write(path, content):
    original_write(path, content)
    if path.as_posix().endswith(suffix):
        os._exit(97)
main.__globals__["write_atomic"] = stop_after_write
sys.exit(main(["--locked", *args]))
"""


class OrchestrationTest(unittest.TestCase):
    def setUp(self):
        role = patch.dict(os.environ, MLMS_ROLE="coordinator")
        role.start()
        os.environ.pop("MLMS_NOTIFY", None)
        self.addCleanup(role.stop)
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.app = Path(workspace.name).resolve() / "app"
        self.app.mkdir()
        subprocess.run(["git", "init", "-q", self.app], check=True)
        subprocess.run([ROOT / "init-project-memory.sh", self.app], check=True, capture_output=True)
        self.memory = self.app / ".mlms"
        self.cli = [sys.executable, ROOT / "orchestrate.py"]
        self.call("init", "Parent goal")

    def call(self, *args, expected=0, payload=None, internal=False, locked_root=None):
        flags = ["--locked"] if internal else []
        env = os.environ.copy()
        env.pop("MLMS_LOCKED_ROOT", None)
        if locked_root is not None:
            env["MLMS_LOCKED_ROOT"] = str(locked_root)
        result = subprocess.run([*self.cli, *flags, self.app, "run", *map(str, args)],
                                env=env, input=payload, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, expected, (args, result.stdout, result.stderr))
        return json.loads(result.stdout) if expected == 0 else result.stderr

    def start(self, worker, backend="subagent"):
        self.call("reserve", worker, "Subgoal for " + worker)
        self.call("bind", worker, backend, worker + "-session")
        return self.call("begin", worker, 1, 0)["ticket"]

    def report(self, worker, ticket, outcome="candidate", payload=CHECKPOINT, expected=0):
        return self.call("report", worker, ticket, outcome, payload=payload, expected=expected)

    def verify(self):
        self.call("check", "tests", "--", sys.executable, "-B", "-c",
                  "from pathlib import Path; assert Path('.mlms/projectBrief.md').is_file()")
        current = self.call("status", "--full")
        evidence = self.memory / "orchestration/run/evidence"
        evidence.mkdir(exist_ok=True)
        (evidence / "review.json").write_text(json.dumps({
            "run": "run", "name": "review", "outcome": "passed", "source": current["source"],
            "cursor": current["cursor"], "observations": [{"criterion": "brief", "observed": "present"}]}))
        self.call("attest", "review", "passed", "Reviewed integration fixture",
                  "--source", current["source"], "--cursor", current["cursor"])

    def close_run(self, *args, cursor=None, expected=0):
        if cursor is None:
            cursor = self.call("status")["cursor"]
        return self.call("complete", *args, "--cursor", cursor, expected=expected)

    def stop_after_write(self, suffix, *args):
        result = subprocess.run([ROOT / "mlms-lock.sh", self.app, "--", sys.executable, "-c",
                                 STOP_AFTER_WRITE, ROOT / "orchestrate.py", suffix,
                                 self.app, "run", *map(str, args)],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 97, (args, result.stdout, result.stderr))

    def subgoal(self, name, checkout=None, *options):
        record = self.call("subgoal", name, checkout or self.app, "Verify " + name, *options)
        return Path(record["context_root"])

    def finish(self, folder, decision):
        record = folder / "subgoal.md"
        text = record.read_text().replace("## Status\nactive", "## Status\ncompleted")
        record.write_text(text + "Tests passed. Ready to integrate.\n")
        draft = folder / "decisions" / "001-store.md"
        draft.write_text(decision)
        return draft

    def consolidate(self, sources, result, name="001-store.md"):
        target = self.app / ".mlms.sup/run/consolidated" / name
        target.write_text(f"Sources: {sources}\n{result}")
        return target

    def test_worktree_reads_and_coordinator_writes(self):
        def git(*args):
            return subprocess.check_output(["git", "-C", self.app, *args], text=True)
        self.assertFalse((self.memory / ".git").exists())
        git("config", "user.name", "Test")
        git("config", "user.email", "test@example.invalid")
        git("commit", "-qm", "base", "--allow-empty")
        linked = self.app.parent / "linked"
        git("worktree", "add", "-qb", "feature", linked)
        folder = self.subgoal("api", linked)
        self.assertEqual(folder, self.app / ".mlms.sup/run/api")
        context = subprocess.check_output([ROOT / "select-context.sh", linked], text=True)
        self.assertIn(f"context_root={folder}\n", context)
        self.call("subgoal", "other", linked, "duplicate checkout", expected=1)
        self.assertNotEqual(subprocess.run([*self.cli, linked, "run", "pause", "1", "Why?"],
                                           capture_output=True).returncode, 0)
        self.assertEqual(json.loads(subprocess.check_output([*self.cli, linked, "run", "status"])),
                         self.call("status"))
        with patch.dict(os.environ, MLMS_ROLE="worker"):
            self.call("reserve", "worker", "Write attempt", expected=1)
            self.assertEqual(self.call("status")["workers"], {})
        self.assertEqual(git("ls-files", "--others", "--exclude-standard", "--",
                             ".mlms.sup", ".mlms/orchestration"), "")
        git("checkout", "-qb", "changed")
        self.call("reserve", "worker", "Wrong branch", expected=1)
        (self.app / "unrelated").touch()
        git("add", "unrelated")
        subprocess.run([ROOT / "mlms-commit.sh", self.app, "memory", "projectBrief.md"],
                       capture_output=True, check=True)
        self.assertEqual(git("diff", "--cached", "--name-only"), "unrelated\n")
        self.assertEqual(git("ls-tree", "-r", "--name-only", "HEAD"), ".mlms/projectBrief.md\n")

        clone = self.app.parent / "fresh"
        git("clone", "-q", str(self.app), str(clone))
        self.assertNotEqual(subprocess.run([*self.cli, clone, "new", "init", "New goal"],
                                           capture_output=True).returncode, 0)
        subprocess.run([ROOT / "init-project-memory.sh", clone], capture_output=True, check=True)
        subprocess.run([*self.cli, clone, "new", "init", "New goal"], capture_output=True, check=True)
        self.assertTrue((clone / ".mlms/orchestration/new/run.json").is_file())

    def test_repeated_reconciliation_preserves_review(self):
        subprocess.run(["git", "-C", self.app, "-c", "user.name=Test", "-c",
                        "user.email=test@example.invalid", "commit", "-qm", "base",
                        "--allow-empty"], check=True)
        record = self.subgoal("api") / "subgoal.md"
        reconcile = [ROOT / "reconcile-subgoal.sh", self.app, "api", "HEAD"]
        subprocess.run(reconcile, check=True, capture_output=True)
        before = record.read_bytes()
        review = self.call("status", "--full")["review"]
        subprocess.run(reconcile, check=True, capture_output=True)
        self.assertEqual(record.read_bytes(), before)
        self.assertEqual(self.call("status", "--full")["review"], review)

    def test_legacy_reconciliation_preserves_pending_publication(self):
        subprocess.run(["git", "-C", self.app, "-c", "user.name=Test", "-c",
                        "user.email=test@example.invalid", "commit", "-qm", "base",
                        "--allow-empty"], check=True)
        folder = self.subgoal("api")
        draft = self.finish(folder, "Reviewed")
        self.consolidate("api/001-store.md", "Reviewed")
        reconcile = [ROOT / "reconcile-subgoal.sh", self.app, "api", "HEAD"]
        subprocess.run(reconcile, check=True, capture_output=True)

        # A run started before --run stored only the subgoal ID in this marker.
        record = folder / "subgoal.md"
        legacy = record.read_bytes().replace(b"mlms-reconcile:run:api:", b"mlms-reconcile:api:")
        self.assertIn(b"mlms-reconcile:api:", legacy)
        record.write_bytes(legacy)
        self.verify()
        reviewed = self.call("status", "--full")
        self.stop_after_write("/run/run.json", "complete", "Delivered", "--success",
                              "--evidence", "Verified", "--cursor", reviewed["cursor"],
                              "--review", reviewed["review"])
        self.assertTrue(self.call("status")["publication_pending"])
        for options in ([], ["--run", "run"]):
            subprocess.run([*reconcile, *options], check=True, capture_output=True)
            self.assertEqual(record.read_bytes(), legacy)
        self.call("clean")
        self.assertFalse(self.call("status")["publication_pending"])
        self.assertFalse(folder.exists())
        self.assertEqual((self.memory / "decisions" / draft.name).read_text(), "Reviewed")

    def test_success_only_cleans_reviewed_run(self):
        first = self.subgoal("api")
        self.finish(first, "Decision")
        self.consolidate("api/001-store.md", "Decision")
        other = [*self.cli, self.app, "other"]
        subprocess.run([*other, "init", "Other goal"], capture_output=True, check=True)
        folder = json.loads(subprocess.check_output([*other, "subgoal", "api", self.app, "Other API"]))
        self.verify()
        self.close_run("Done", "--evidence", "Parent tests", "--success", "--review",
                       self.call("status", "--full")["review"])
        self.assertFalse(first.exists())
        self.assertTrue((Path(folder["context_root"]) / "subgoal.md").is_file())

    def test_preflight_is_read_only_and_completion_rechecks_destinations(self):
        folder = self.subgoal("api")
        self.finish(folder, "Use files")
        self.consolidate("api/001-store.md", "Use files")
        self.verify()
        reviewed = self.call("status", "--full")

        # An existing lock and worker role must not prevent a read-only preview.
        lock = self.memory / ".update-lock"
        lock.mkdir()
        (lock / "owner").write_text("held\n")

        def contents():
            return {p: p.read_bytes() if p.is_file() else None
                    for root in (self.memory, self.app / ".mlms.sup") for p in root.rglob("*")}

        before = contents()
        with patch.dict(os.environ, MLMS_ROLE="worker"):
            result = self.call("preflight")
        self.assertTrue(result["ready"])
        self.assertEqual(result["blockers"], [])
        self.assertEqual(result["counts"], {"subgoals": 1, "completed_subgoals": 1,
                                             "proposals": 1, "consolidated": 1})
        self.assertEqual(contents(), before)
        self.assertEqual(self.call("status", "--full"), reviewed)
        (lock / "owner").unlink()
        lock.rmdir()

        # The target is outside the review digest. Completion must recheck it.
        target = self.memory / "decisions/001-store.md"
        target.parent.mkdir()
        target.write_text("Another decision")
        error = self.close_run("Done", "--evidence", "Verified", "--success", "--review",
                               reviewed["review"], cursor=reviewed["cursor"], expected=1)
        self.assertIn("conflict with existing ADR", error)
        self.assertEqual(self.call("status", "--full"), reviewed)
        self.assertEqual(target.read_text(), "Another decision")

    def test_preflight_detects_missing_runtime_exclusions(self):
        # Simulate a branch without the project's ignore rules. The common
        # exclude file must still protect this clone until a rule is lost.
        (self.app / ".gitignore").unlink()
        self.verify()
        exclude = self.app / ".git/info/exclude"
        original = exclude.read_text()
        before = self.call("status", "--full")
        for path in (".mlms.sup", ".mlms/orchestration", ".mlms/executions", ".mlms/.update-lock"):
            with self.subTest(path=path):
                changed = original.replace(f"/{path}/\n", "")
                self.assertNotEqual(original, changed)
                exclude.write_text(changed)
                with patch.dict(os.environ, MLMS_ROLE="worker"):
                    preview = self.call("preflight")
                self.assertFalse(preview["ready"])
                error = self.close_run("Done", "--evidence", "Verified", "--success", expected=1)
                self.assertIn("init-project-memory.sh", error)
                self.assertIn(path, error)
                self.assertIn(error.strip(), preview["blockers"])
                self.assertEqual(exclude.read_text(), changed)
                self.assertEqual(self.call("status", "--full"), before)
        exclude.write_text(original)
        self.assertTrue(self.call("preflight")["ready"])

    def test_preflight_rejects_tracked_runtime_files(self):
        git = ["git", "-C", self.app]
        subprocess.run([*git, "add", "-f", "--", ".mlms/orchestration/run/run.json"], check=True)
        before = self.call("status", "--full")
        index = subprocess.check_output([*git, "ls-files", "--stage"])
        preview = self.call("preflight")
        self.assertFalse(preview["ready"])
        error = self.close_run("Done", "--evidence", "Verified", "--success", expected=1)
        self.assertIn("runtime files must be untracked", error)
        self.assertIn("runtime files must be untracked", " ".join(preview["blockers"]))
        self.assertEqual(subprocess.check_output([*git, "ls-files", "--stage"]), index)
        self.assertEqual(self.call("status", "--full"), before)

    def test_preflight_reports_multiple_blockers_together(self):
        parent = self.subgoal("api")
        child = self.subgoal("tests", self.app, "--parent", "api")
        self.finish(child, "Use files")
        (parent / "decisions/other.md").write_text("Missing")
        self.consolidate("tests/001-store.md, tests/001-store.md, api/unknown.md", "Combine")
        target = self.memory / "decisions/001-store.md"
        target.parent.mkdir()
        target.write_text("Conflict")
        self.verify()
        self.call("reserve", "tester", "Work")
        self.call("pause", 1, "Approval?")
        before = self.call("status", "--full")
        result = self.call("preflight")
        self.assertFalse(result["ready"])
        self.assertEqual(result["counts"], {"subgoals": 2, "completed_subgoals": 1,
                                             "proposals": 2, "consolidated": 1})
        self.assertCountEqual(result["blockers"], [
            "run is paused", "worker tester: reserved", "unfinished subgoal: api/subgoal.md",
            "missing ADR source: api/other.md", "proposal assigned twice: tests/001-store.md",
            "unknown ADR source: api/unknown.md", f"conflict with existing ADR: {target}"])
        self.assertEqual(self.call("status", "--full"), before)
        self.assertEqual(target.read_text(), "Conflict")

    def test_preflight_without_subgoals_skips_publication_checks(self):
        # Like complete, skip unrelated destination files when no publication is planned.
        (self.memory / "decisions").write_text("Unrelated")
        self.verify()
        preview = self.call("preflight")
        self.assertTrue(preview["ready"])
        self.assertEqual(preview["counts"], {"subgoals": 0, "completed_subgoals": 0,
                                             "proposals": 0, "consolidated": 0})
        self.close_run("Done", "--evidence", "Verified", "--success")

    def test_preflight_without_adrs_and_after_closure(self):
        record = self.subgoal("api") / "subgoal.md"
        record.write_text(record.read_text().replace("## Status\nactive", "## Status\ncompleted"))
        self.verify()
        preview = self.call("preflight")
        self.assertTrue(preview["ready"])
        self.assertEqual(preview["counts"]["proposals"], 0)
        self.close_run("Done", "--evidence", "Verified", "--success", "--review",
                       self.call("status", "--full")["review"])
        closed = self.call("preflight")
        self.assertFalse(closed["ready"])
        self.assertEqual(closed["blockers"], ["run is complete"])
        self.assertFalse((self.app / ".mlms.sup").exists())

    def test_adr_conflicts_and_stale_review_keep_all_drafts(self):
        parent = self.subgoal("api")
        child = self.subgoal("tests", self.app, "--parent", "api")
        self.verify()
        close = ("Verified", "--evidence", "Integration passed", "--success", "--review")
        self.close_run(*close, self.call("status", "--full")["review"], expected=1)
        first = self.finish(parent, "Use files")
        second = self.finish(child, "Use DB")
        reviewed = self.call("status", "--full")
        self.close_run(*close, reviewed["review"], expected=1)
        self.assertEqual(first.read_text(), "Use files")
        self.assertEqual(second.read_text(), "Use DB")
        self.assertFalse((self.memory / "decisions").exists())
        consolidated = self.consolidate("api/001-store.md", "Use files")
        self.close_run(*close, self.call("status", "--full")["review"], expected=1)
        self.consolidate("api/001-store.md, tests/001-store.md", "Use files")
        second.write_text("Use files")
        self.close_run(*close, reviewed["review"], expected=1)
        target = self.memory / "decisions" / first.name
        target.parent.mkdir()
        target.write_text("Previous decision")
        digest = self.call("status", "--full")["review"]
        self.close_run(*close, digest, expected=1)
        self.assertEqual(target.read_text(), "Previous decision")
        self.assertTrue(consolidated.exists())
        self.assertEqual(self.call("status")["phase"], "running")
        target.write_text("Use files")
        ignored = self.app / ".gitignore"
        original = ignored.read_bytes()
        ignored.write_text("/.mlms/decisions/\n")
        self.verify()
        self.close_run(*close, digest, expected=1)
        self.assertTrue(first.exists())
        ignored.write_bytes(original)
        self.verify()
        self.close_run(*close, digest)
        self.assertEqual(target.read_text(), "Use files")
        self.assertFalse((self.app / ".mlms.sup").exists())

    def test_retry_after_interrupted_subgoal_creation(self):
        self.stop_after_write("/api/subgoal.md", "subgoal", "api", self.app, "Verify api")
        self.call("subgoal", "api", self.app, "Another goal", expected=1)
        self.subgoal("api")
        self.assertEqual(self.call("status")["cursor"], 1)
        self.call("complete", "Done", "--success", "--evidence", "Tests", "--cursor", 1,
                  "--review", self.call("status", "--full")["review"], expected=1)

    def test_only_consolidated_decisions_are_published(self):
        first = self.subgoal("api")
        self.finish(first, "Use files")
        second = self.subgoal("tests")
        self.finish(second, "Validate file contents")
        (second / "decisions/002-other.md").write_text("Separate decision")
        self.consolidate("api/001-store.md, tests/001-store.md", "Use validated files")
        self.consolidate("tests/002-other.md", "Independent", "002-other.md")
        self.verify()
        self.close_run("Done", "--evidence", "Verified", "--success", "--review",
                       self.call("status", "--full")["review"])
        decisions = self.memory / "decisions"
        self.assertEqual({p.name: p.read_text() for p in decisions.iterdir()},
                         {"001-store.md": "Use validated files", "002-other.md": "Independent"})
        self.assertFalse((self.app / ".mlms.sup").exists())

    def test_publication_recovery_after_committed_success(self):
        folder = self.subgoal("api")
        draft = self.finish(folder, "Reviewed")
        self.consolidate("api/001-store.md", "Reviewed")
        keep = folder / "personal.txt"
        keep.write_text("Keep")
        self.verify()
        reviewed = self.call("status", "--full")
        self.stop_after_write("/run/run.json", "complete", "Delivered", "--success",
                              "--evidence", "Verified", "--cursor", reviewed["cursor"],
                              "--review", reviewed["review"])
        self.assertTrue(self.call("status")["publication_pending"])
        pending = self.call("status")
        self.assertNotIn("notifications", pending)
        draft.write_text("Changed")
        self.call("clean", expected=1)
        self.assertEqual(draft.read_text(), "Changed")
        draft.write_text("Reviewed")
        self.call("clean")
        self.call("clean")
        updates = self.call("status", "--since", pending["cursor"])
        self.assertEqual([item["event"] for item in updates["notifications"]], ["success"])
        self.assertEqual(updates["cursor"], self.call("status", "--full")["revision"])
        self.assertFalse(self.call("status")["publication_pending"])
        self.assertFalse(draft.exists())
        self.assertEqual(keep.read_text(), "Keep")
        self.assertEqual((self.memory / "decisions" / draft.name).read_text(), "Reviewed")

    def test_unsuccessful_closure_and_symlinks_preserve_context(self):
        folder = self.subgoal("api")
        draft = self.finish(folder, "Reviewed")
        self.consolidate("api/001-store.md", "Reviewed")
        outside = self.app.parent / "outside"
        outside.mkdir()
        (self.memory / "decisions").symlink_to(outside, target_is_directory=True)
        self.verify()
        self.close_run("Done", "--evidence", "Verified", "--success", "--review",
                       self.call("status", "--full")["review"], expected=1)
        self.close_run("Stopped", "--evidence", "Missing integration", "--remaining", "Integrate")
        self.call("clean")
        self.assertEqual(draft.read_text(), "Reviewed")
        self.assertFalse(list(outside.iterdir()))

    def test_stale_commands_cannot_change_newer_slices(self):
        first = self.start("worker")
        self.report("worker", first)
        self.call("rework", "worker", first, "Change requested")
        self.call("begin", "worker", 1, 0, expected=1)
        second = self.call("begin", "worker", 1, first)["ticket"]
        self.call("interrupt", "worker", first, "Old slice stopped", expected=1)
        self.call("guard", "worker", first, expected=1)
        self.report("worker", first, expected=1)
        self.call("guard", "worker", second)
        unverified = json.loads(CHECKPOINT)
        unverified["evidence"] = ""
        self.report("worker", second, payload=json.dumps(unverified), expected=1)
        self.report("worker", second)
        self.call("accept", "worker", first, "Old review", expected=1)
        self.call("rework", "worker", first, "Old review", expected=1)
        self.call("accept", "worker", second, "Independent review of current slice")
        record = self.call("status", "--worker", "worker")
        self.assertEqual(record["status"], "accepted")
        self.assertEqual(record["ticket"], second)
        self.assertEqual([item["ticket"] for item in record["checkpoints"]], [first, second])

    def test_pause_resume_and_blocked_completion(self):
        ticket = self.start("worker", "chat")
        self.call("reserve", "pending", "Independent work")
        self.call("pause", 1, "Need approval")
        self.call("guard", "worker", ticket, expected=1)
        self.call("resume", 1, "Approved", expected=1)
        self.call("interrupt", "worker", ticket, "Runtime confirmed stopped")
        self.call("resume", 1, "Approved", expected=1)
        pending_revision = self.call("status")["workers"]["pending"]["revision"]
        self.call("cancel", "pending", pending_revision, "Confirmed setup stopped")
        epoch = self.call("resume", 1, "Approved")["epoch"]
        self.call("pause", 1, "Stale pause", expected=1)
        self.call("pause", epoch, "Second decision")
        self.call("resume", 1, "Stale approval", expected=1)
        epoch = self.call("resume", epoch, "Second approval")["epoch"]
        self.call("begin", "worker", epoch - 1, ticket, expected=1)
        ticket = self.call("begin", "worker", epoch, ticket)["ticket"]
        self.report("worker", ticket, "blocked", expected=1)
        blocked = json.loads(CHECKPOINT)
        blocked["blocker"] = "Environment unavailable"
        self.report("worker", ticket, "blocked", json.dumps(blocked))
        self.close_run("Done", "--evidence", "Parent tests", expected=1)
        ticket = self.call("begin", "worker", epoch, ticket)["ticket"]
        blocked["blocker"] = "Required tool still unavailable"
        self.report("worker", ticket, "blocked", json.dumps(blocked))
        status = self.call("status")["workers"]["worker"]
        self.assertEqual(status["checkpoint"]["blocker"], blocked["blocker"])
        self.close_run("Done", "--evidence", "Parent tests", expected=1)
        ticket = self.call("begin", "worker", epoch, ticket)["ticket"]
        self.report("worker", ticket)
        self.call("accept", "worker", ticket, "Independent checks passed")
        self.close_run("Done", expected=2)
        self.close_run("Done", "--evidence", "Parent tests", expected=1)
        self.close_run("Done", "--evidence", "Parent tests passed", "--remaining", "None")
        archived = self.call("status", "--full")
        self.assertEqual(archived["verification"], "Parent tests passed")
        self.assertEqual(archived["workers"]["pending"]["status"], "cancelled")
        self.assertEqual(archived["workers"]["worker"]["review"], "Independent checks passed")

    def test_checkpoint_contention_preserves_both_workers(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            reservations = [pool.submit(self.call, "reserve", worker, "Work for " + worker)
                            for worker in ("first", "second")]
            for reservation in reservations:
                self.assertEqual(reservation.result()["status"], "reserved")
        self.call("bind", "first", "subagent", "first-session")
        self.call("bind", "second", "cli", "second-session")
        first = self.call("begin", "first", 1, 0)["ticket"]
        second = self.call("begin", "second", 1, 0)["ticket"]
        lock = self.memory / ".update-lock"
        lock.mkdir()
        self.report("first", first, expected=75)
        self.assertEqual(self.call("status", "--worker", "first")["status"], "running")
        lock.rmdir()
        with ThreadPoolExecutor(max_workers=2) as pool:
            first_report = pool.submit(self.report, "first", first)
            second_report = pool.submit(self.report, "second", second)
            self.assertEqual(first_report.result()["status"], "candidate")
            self.assertEqual(second_report.result()["status"], "candidate")
        workers = self.call("status", "--full")["workers"]
        self.assertEqual({worker["status"] for worker in workers.values()}, {"candidate"})
        with ThreadPoolExecutor(max_workers=2) as pool:
            reviews = [pool.submit(self.call, "accept", worker, ticket, "Independent review " + worker)
                       for worker, ticket in (("first", first), ("second", second))]
            for review in reviews:
                self.assertEqual(review.result()["status"], "accepted")
        accepted = self.call("status", "--full")["workers"]
        self.assertEqual(set(accepted), {"first", "second"})
        for worker in ("first", "second"):
            self.assertEqual(accepted[worker]["review"], "Independent review " + worker)
            self.assertEqual(accepted[worker]["checkpoints"], workers[worker]["checkpoints"])

    def test_internal_mode_requires_lock_context(self):
        self.call("reserve", "worker", "Subgoal", expected=1, internal=True)
        self.call("reserve", "worker", "Subgoal", expected=1, internal=True, locked_root=self.memory)
        lock = self.memory / ".update-lock"
        lock.mkdir()
        (lock / "owner").write_text(f"pid={os.getppid()}\n", encoding="utf-8")
        self.call("reserve", "worker", "Subgoal", expected=1, internal=True, locked_root=self.memory)
        self.assertEqual(self.call("status")["workers"], {})

    def test_cancellation_does_not_apply_to_changed_worker(self):
        reserved = self.call("reserve", "worker", "Prepare workspace")
        bound = self.call("bind", "worker", "cli", "running-session")
        self.call("cancel", "worker", reserved["revision"], "Setup failed", expected=1)
        self.assertEqual(self.call("status", "--worker", "worker")["status"], "ready")
        self.call("cancel", "worker", bound["revision"], "Runtime confirmed stopped")
        self.close_run("Stopped before integration", "--evidence", "Checks not run",
                       "--remaining", "Integration and tests")
        summary = self.call("status")
        self.assertEqual(summary["phase"], "complete")
        self.assertEqual(summary["result"], "Stopped before integration")
        self.assertEqual(summary["remaining"], "Integration and tests")
        self.assertEqual(self.call("status", "--full")["workers"]["worker"]["status"], "cancelled")
        # Older compact records kept remaining work only in the full archive.
        canonical = self.memory / "orchestration" / "run" / "run.json"
        legacy = json.loads(canonical.read_text(encoding="utf-8"))
        del legacy["remaining"]
        canonical.write_text(json.dumps(legacy), encoding="utf-8")
        self.assertEqual(self.call("status")["remaining"], "Integration and tests")

    def test_restart_recovers_lost_replies_and_preserves_accepted_work(self):
        ticket = self.start("worker")
        active = self.call("status", "--worker", "worker")
        self.assertEqual((active["status"], active["ticket"]), ("running", ticket))
        self.report("worker", ticket, payload="{", expected=1)
        self.assertEqual(self.call("status", "--worker", "worker"), active)

        # Discard command responses and recover state through a fresh CLI invocation.
        self.report("worker", ticket)
        candidate = self.call("status", "--worker", "worker")
        self.report("worker", ticket, expected=1)
        self.assertEqual(self.call("status", "--worker", "worker"), candidate)
        self.call("accept", "worker", ticket, "Coordinator checked the output")
        accepted = self.call("status", "--worker", "worker")
        self.call("accept", "worker", ticket, "Duplicate decision", expected=1)
        self.assertEqual(self.call("status", "--worker", "worker"), accepted)
        self.assertEqual(accepted["status"], "accepted")
        self.assertEqual(accepted["checkpoints"], candidate["checkpoints"])
        self.assertEqual(accepted["review"], "Coordinator checked the output")

    def test_completion_requires_the_reviewed_snapshot(self):
        reviewed = self.call("status", "--full")
        self.call("pause", 1, "Additional tests needed")
        self.call("resume", 1, "Tests are unavailable; record as unfinished")
        revision = self.call("reserve", "tests", "Required tests")["revision"]
        self.call("cancel", "tests", revision, "Test environment unavailable")
        current = self.call("status", "--full")
        self.call("complete", "Delivered", "--evidence", "Old coordinator review", expected=2)
        self.close_run("Delivered", "--evidence", "Old coordinator review", "--remaining", "None",
                       cursor=reviewed["cursor"], expected=1)
        self.assertEqual(self.call("status", "--full"), current)
        self.close_run("Delivery unverified", "--evidence", "Tests were not run",
                       "--remaining", "Required tests", cursor=current["cursor"])
        summary = self.call("status")
        self.assertEqual((summary["phase"], summary["verification"], summary["remaining"]),
                         ("complete", "Tests were not run", "Required tests"))

    def test_worker_exit_without_a_checkpoint_keeps_prior_work(self):
        with subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"],
                              stdin=subprocess.PIPE) as runtime:
            self.call("reserve", "worker", "Work in two slices")
            self.call("bind", "worker", "cli", runtime.pid)
            previous = self.call("begin", "worker", 1, 0)["ticket"]
            self.report("worker", previous, "idle")
            ticket = self.call("begin", "worker", 1, previous)["ticket"]
            runtime.terminate()
            self.assertEqual(runtime.wait(timeout=5), -signal.SIGTERM)

        active = self.call("status")["workers"]["worker"]
        self.assertEqual((active["status"], active["ticket"], active["checkpoint"]["ticket"]),
                         ("running", ticket, previous))
        self.close_run("Delivered", "--evidence", "Prior slice", expected=1)
        interrupted = self.call("interrupt", "worker", ticket, "Observed process exit")
        self.report("worker", ticket, expected=1)
        self.call("cancel", "worker", interrupted["revision"], "No replacement runtime")
        archived = self.call("status", "--worker", "worker")
        self.assertEqual(archived["status"], "cancelled")
        self.assertEqual([checkpoint["ticket"] for checkpoint in archived["checkpoints"]], [previous])

    def test_interrupted_writes_leave_a_recoverable_state(self):
        self.stop_after_write("/run/run.json", "reserve", "worker", "Fix a regression")
        self.call("reserve", "worker", "Duplicate reservation", expected=1)
        self.stop_after_write("/run/run.json", "bind", "worker", "local-agent", "local-session")
        bound = self.call("status", "--worker", "worker")
        self.assertEqual((bound["status"], bound["backend"], bound["handle"]),
                         ("ready", "local-agent", "local-session"))
        self.call("bind", "worker", "local-agent", "other-session", expected=1)
        ticket = self.call("begin", "worker", 1, 0)["ticket"]
        claim = json.loads(CHECKPOINT)
        claim.update(summary="Worker claims completion", evidence="Required tests not run")
        self.report("worker", ticket, payload=json.dumps(claim))
        candidate = self.call("status", "--worker", "worker")
        self.assertEqual(candidate["status"], "candidate")
        self.assertNotIn("review", candidate)
        self.close_run("Delivered", "--evidence", "Worker claim", expected=1)

        self.call("rework", "worker", ticket, "Run the required tests first")
        ticket = self.call("begin", "worker", 1, ticket)["ticket"]
        self.report("worker", ticket)
        candidate = self.call("status", "--worker", "worker")
        self.stop_after_write("/archive/workers/worker.json", "accept", "worker", ticket, "Review")
        self.assertEqual(self.call("status", "--worker", "worker"), candidate)
        self.stop_after_write("/run/run.json", "accept", "worker", ticket, "Independent checks passed")
        reviewed = self.call("status", "--full")
        self.assertEqual(reviewed["workers"]["worker"]["review"], "Independent checks passed")

        args = ("complete", "Delivered", "--cursor", reviewed["cursor"], "--evidence", "Integration checks")
        self.stop_after_write("/archive/summary.md", *args)
        self.assertEqual(self.call("status", "--full"), reviewed)
        self.call(*args)
        completed = self.call("status", "--full")
        self.call(*args, expected=1)
        self.assertEqual(self.call("status", "--full"), completed)
        self.assertEqual(completed["workers"]["worker"], reviewed["workers"]["worker"])


class LockRetryTest(unittest.TestCase):
    def test_validate_input_before_lock_and_resend_on_contention(self):
        run_with_lock = runpy.run_path(str(ROOT / "orchestrate.py"))["run_with_lock"]
        args = argparse.Namespace(checkout="unused", command="report")
        with patch("subprocess.run") as lock, patch("time.sleep"):
            with patch("sys.stdin", io.StringIO("{")), self.assertRaises(ValueError):
                run_with_lock(args, [])
            lock.assert_not_called()
            lock.side_effect = [subprocess.CompletedProcess([], 75, stderr="busy"),
                                subprocess.CompletedProcess([], 0, stderr="")]
            with patch("sys.stdin", io.StringIO(CHECKPOINT)):
                self.assertEqual(run_with_lock(args, []), 0)
            self.assertEqual(lock.call_count, 2)
            for attempt in lock.call_args_list:
                self.assertEqual(json.loads(attempt.kwargs["input"]), json.loads(CHECKPOINT))


if __name__ == "__main__":
    unittest.main()
