"""Exercise the verification contract through the same CLI the coordinator uses."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class VerificationTest(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.app = Path(workspace.name).resolve() / "test app"
        self.app.mkdir()
        self.env = dict(os.environ, MLMS_ROLE="coordinator")
        self.env.pop("MLMS_LOCKED_ROOT", None)
        self.env.pop("MLMS_NOTIFY", None)
        self.git("init", "-q")
        subprocess.run([ROOT / "init-project-memory.sh", self.app], env=self.env,
                       capture_output=True, check=True)
        self.code = self.app / "app.py"
        self.code.write_text("result = 1\n")
        (self.app / "check.py").write_text("from app import result\nassert result == 1\n")
        self.git("add", "app.py", "check.py", ".gitignore")
        self.git("commit", "-qm", "base")

    def git(self, *args):
        subprocess.run(["git", "-C", self.app, "-c", "commit.gpgsign=false",
                        "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                       capture_output=True, check=True)

    def call(self, *args, expected=0, role="coordinator", payload=None):
        result = subprocess.run([sys.executable, ROOT / "orchestrate.py", self.app, "run",
                                 *map(str, args)], env=dict(self.env, MLMS_ROLE=role),
                                input=payload, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, expected, (args, result.stdout, result.stderr))
        return json.loads(result.stdout) if result.stdout else None

    def snapshot(self):
        return self.call("status", "--full")

    def run_tests(self, expected=0):
        return self.call("check", "tests", "--", sys.executable, "-B", "check.py", expected=expected)

    def attest(self, name, result="passed", **kwargs):
        current = self.snapshot()
        return self.call("attest", name, result, "Reviewed the example", "--source",
                         current["source"], "--cursor", current["cursor"], **kwargs)

    def finish(self, ready):
        self.assertEqual(self.call("preflight")["ready"], ready)
        current = self.snapshot()
        review = ["--review", current["review"]] if current.get("subgoals") else []
        self.call("complete", "Done", "--cursor", current["cursor"], "--success", *review,
                  "--evidence", "Coordinator summary", expected=0 if ready else 1)
        if not ready:
            self.assertEqual(self.snapshot(), current)

    def test_changes_during_checks_and_worker_rework_require_new_evidence(self):
        self.call("init", "Example")
        changed = self.call("check", "tests", "--", sys.executable, "-c",
                            "open('extra', 'w').write('unexpected change')", expected=1)
        self.assertEqual(changed["status"], "stale")
        self.assertEqual(changed["notification"]["event"], "rework")
        self.call("reserve", "worker", "Example")
        self.call("bind", "worker", "cli", "worker1")
        self.call("begin", "worker", 1, 0)
        report = {"summary": "candidate", "evidence": "fixture", "progress": "done",
                  "next": "review", "blocker": ""}
        self.call("report", "worker", 1, "candidate", payload=json.dumps(report))
        self.run_tests()
        self.attest("review")
        result = self.call("rework", "worker", 1, "Missed edge case")
        self.assertEqual(result["notification"]["event"], "rework")
        self.assertEqual(self.snapshot()["checks"]["review"]["status"], "stale")

    def test_old_linked_assignment_needs_integration_and_current_worktree(self):
        self.call("init", "Example")
        sibling = self.app.parent / "linked"
        self.git("worktree", "add", "-qb", "feature", sibling)
        folder = Path(self.call("subgoal", "ui", sibling, "Review UI")["context_root"])
        record = folder / "subgoal.md"
        record.write_text(record.read_text().replace("## Status\nactive", "## Status\ncompleted"))
        path = self.app / ".mlms/orchestration/run/run.json"
        legacy = json.loads(path.read_text())
        del legacy["subgoals"]["ui"]["worktree"]
        del legacy["checks"]
        path.write_text(json.dumps(legacy))
        self.run_tests()
        self.attest("review")
        self.finish(False)
        self.call("check", "integration", "--", sys.executable, "-B", "check.py")
        self.assertTrue(self.call("preflight")["ready"])
        (sibling / "app.py").write_text("result = 2\n")
        self.finish(False)
        self.assertTrue(folder.exists())

    def test_notifications_leave_lock_before_delivery(self):
        log = self.app.parent / "received.jsonl"
        receiver = self.app.parent / "mock receiver"
        receiver.write_text("#!/bin/sh\n"
                            "test -z \"$MLMS_ROLE$MLMS_LOCKED_ROOT$MLMS_NOTIFY\" || exit 5\n"
                            "test ! -d \"$TEST_APP/.mlms/.update-lock\" || exit 6\n"
                            "cat >> \"$TEST_LOG\"; echo >> \"$TEST_LOG\"\n")
        receiver.chmod(0o700)
        self.env.update(MLMS_NOTIFY=str(receiver), TEST_LOG=str(log), TEST_APP=str(self.app))
        self.call("init", "Example")
        question = self.call("pause", 1, "Which locale?")
        self.call("resume", 1, "German")
        failure = self.call("check", "tests", "--", sys.executable, "-c", "exit(2)", expected=1)
        self.run_tests()
        self.attest("review")
        self.finish(True)
        received = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertEqual([item["event"] for item in received], ["question", "rework", "success"])
        self.assertEqual(received[:2], [question["notification"], failure["notification"]])
        self.assertEqual(received, self.snapshot()["notifications"])
        self.assertEqual(self.call("status", "--since", received[1]["cursor"])["notifications"], received[2:])
        self.call("clean")
        self.assertEqual(len(log.read_text().splitlines()), 3)

    def test_unavailable_receiver_does_not_lose_a_blocker(self):
        self.env["MLMS_NOTIFY"] = str(self.app.parent / "missing")
        self.call("init", "Example")
        event = self.call("pause", 1, "Approve?")["notification"]
        self.assertEqual(self.snapshot()["notifications"], [event])
        self.assertEqual(self.snapshot()["phase"], "paused")

    def test_conflicted_index_blocks_even_after_passing_check(self):
        self.call("init", "Example")
        self.run_tests()
        self.attest("review")
        self.git("switch", "-qc", "other")
        self.code.write_text("result = 2\n")
        self.git("commit", "-am", "change", "-q")
        self.git("switch", "-q", "-")
        self.code.write_text("result = 3\n")
        self.git("commit", "-am", "independent change", "-q")
        with self.assertRaises(subprocess.CalledProcessError):
            self.git("merge", "other")
        self.assertIn("resolve Git conflicts", self.snapshot()["source_error"])
        self.finish(False)

    def test_missing_required_checks_and_ui_story_block_success(self):
        self.call("init", "Example", "--require", "lint", "--review-skill", "example", "--ui-story")
        checks = self.snapshot()["checks"]
        self.assertEqual(set(checks), {"tests", "review", "lint", "example", "ui-story"})
        self.assertTrue(all(item["status"] == "not-run" for item in checks.values()))
        self.finish(False)
        self.run_tests()
        self.call("check", "lint", "--", sys.executable, "-c",
                  "import ast; ast.parse(open('app.py').read())")
        self.attest("review")
        self.attest("example")
        self.finish(False)
        self.attest("ui-story")
        self.finish(True)
        self.assertTrue(self.snapshot()["success"])

    def test_failed_rerun_revokes_pass_and_reports_rework(self):
        self.call("init", "Example")
        self.run_tests()
        self.attest("review")
        self.assertTrue(self.call("preflight")["ready"])
        result = self.call("check", "tests", "--", sys.executable, "-c", "raise SystemExit(3)",
                           expected=1)
        self.assertTrue(result["notification"])
        self.assertEqual(self.snapshot()["checks"]["tests"]["status"], "failed")
        self.finish(False)
        self.run_tests()
        self.assertFalse(self.call("preflight")["ready"])
        self.attest("review")
        self.finish(True)

    def test_manual_failure_and_skipped_review_each_require_new_evidence(self):
        self.call("init", "Example")
        for outcome in ("failed", "not-run"):
            with self.subTest(outcome=outcome):
                self.run_tests()
                result = self.attest("review", outcome, expected=1)
                self.assertTrue(result["notification"])
                self.finish(False)

    def test_source_changes_invalidate_results_and_preserve_drafts(self):
        self.call("init", "Example")
        folder = Path(self.call("subgoal", "api", self.app, "Review API")["context_root"])
        record = folder / "subgoal.md"
        record.write_text(record.read_text().replace("## Status\nactive", "## Status\ncompleted"))
        self.run_tests()
        self.attest("review")
        self.assertTrue(self.call("preflight")["ready"])
        extra = self.app / "untracked file"
        extra.write_text("new")
        self.finish(False)
        extra.unlink()
        self.code.write_text("result = 0\n")
        self.finish(False)
        self.git("add", "app.py")
        self.finish(False)
        self.git("commit", "-qm", "regression after review")
        self.finish(False)
        self.assertTrue(record.exists())
        self.run_tests(expected=1)
        self.code.write_text("result = 1\n")
        self.run_tests()
        self.attest("review")
        self.finish(True)
        self.assertFalse(record.exists())

    def test_only_current_coordinator_review_and_real_checks_are_accepted(self):
        self.call("init", "Example")
        self.call("check", "tests", "--", sys.executable, "-c", "pass", role="worker", expected=1)
        self.attest("tests", expected=1)
        first = self.snapshot()
        self.run_tests()
        args = ["attest", "review", "passed", "Reviewed", "--source", first["source"], "--cursor"]
        self.call(*args, first["cursor"], expected=1)
        current = self.snapshot()
        self.code.write_text("result = 2\n")
        self.call(*args, current["cursor"], expected=1)
        self.assertEqual(self.snapshot()["checks"]["review"]["status"], "not-run")


if __name__ == "__main__":
    unittest.main()
