"""Exercise the verification contract through the same CLI the coordinator uses."""

import base64
import hashlib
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
        (self.app / "check.py").write_text(
            "from pathlib import Path\nfrom app import result\n"
            "if Path('../modify').exists(): Path('extra').write_text('unexpected change')\n"
            "assert result == 1 and not Path('../fail').exists()\n")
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

    def proof(self, name, current):
        evidence = self.app / ".mlms/orchestration/run/evidence"
        evidence.mkdir(exist_ok=True)
        report = {"run": "run", "name": name, "source": current["source"], "cursor": current["cursor"],
                  "outcome": "passed", "observations": [{"criterion": "result", "observed": "1"}]}
        if name == "ui-story":
            image = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
                                     "+A8AAQUBAScY42YAAAAASUVORK5CYII=")
            (evidence / "ui-story.png").write_bytes(image)
            report["screenshot_sha256"] = hashlib.sha256(image).hexdigest()
        path = evidence / f"{name}.json"
        path.write_text(json.dumps(report))
        return path

    def attest(self, name, result="passed", **kwargs):
        current = self.snapshot()
        if result == "passed":
            self.proof(name, current)
        return self.call("attest", name, result, "Reviewed the example", "--source",
                         current["source"], "--cursor", current["cursor"], **kwargs)

    def failing_tests(self):
        flag = self.app.parent / "fail"
        flag.touch()
        result = self.run_tests(expected=1)
        flag.unlink()
        return result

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
        (self.app.parent / "modify").touch()
        changed = self.run_tests(expected=1)
        (self.app.parent / "modify").unlink()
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
        failure = self.failing_tests()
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
        self.call("recover-check", "tests", 1, expected=1)

    def test_failed_rerun_revokes_pass_and_reports_rework(self):
        self.call("init", "Example")
        self.run_tests()
        self.attest("review")
        self.assertTrue(self.call("preflight")["ready"])
        result = self.failing_tests()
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

    def exercise_live_check(self, during_check):
        import time

        self.call("init", "Example")
        # Gates live outside the source tree. Every attempt uses the same command.
        gates = self.app.parent
        script = gates / "check.py"
        script.write_text(
            "import time\n"
            "from pathlib import Path\n"
            "root = Path(__file__).parent\n"
            "if (root / 'hold').exists():\n"
            "    if (root / 'started').exists():\n"
            "        (root / 'duplicate').touch()\n"
            "        raise SystemExit(0)\n"
            "    (root / 'started').touch()\n"
            "    deadline = time.monotonic() + 45\n"
            "    while not (root / 'release').exists():\n"
            "        if time.monotonic() >= deadline: raise SystemExit(99)\n"
            "        time.sleep(0.02)\n"
            "    raise SystemExit(3)\n")
        args = ("check", "tests", "--", sys.executable, "-B", str(script))
        self.call(*args)
        self.attest("review")
        (gates / "hold").touch()
        with subprocess.Popen([sys.executable, ROOT / "orchestrate.py", self.app, "run", *args],
                              env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True) as process:
            try:
                deadline = time.monotonic() + 15
                while not (gates / "started").exists():
                    if process.poll() is not None or time.monotonic() >= deadline:
                        self.fail("Check did not reach the gate")
                    time.sleep(0.02)
                self.assertEqual(self.snapshot()["checks"]["tests"]["status"], "running")
                during_check(args)
            finally:
                (gates / "release").touch()
                try:
                    out, err = process.communicate(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate(timeout=15)
                    raise
        self.assertEqual(process.returncode, 1, (out, err))
        (gates / "hold").unlink()
        return args

    def test_duplicate_check_cannot_replace_running_attempt(self):
        def race(args):
            before = self.snapshot()
            attempt = before["checks"]["tests"]["attempt"]
            self.call("recover-check", "tests", attempt, "--interrupted", "premature", expected=1)
            self.call(*args, expected=1)
            self.assertFalse((self.app.parent / "duplicate").exists())
            self.assertEqual(self.snapshot(), before)
            self.finish(False)

        self.exercise_live_check(race)
        self.assertEqual(self.snapshot()["checks"]["tests"]["exit_code"], 3)

    def test_failure_during_pause_requires_new_checks_and_review(self):
        args = self.exercise_live_check(lambda _: self.call("pause", 1, "Which locale?"))
        paused = self.snapshot()
        self.assertEqual(paused["phase"], "paused")
        self.assertEqual([item["event"] for item in paused["notifications"]], ["question", "rework"])
        self.assertEqual(paused["checks"]["tests"]["exit_code"], 3)
        self.assertEqual(paused["checks"]["review"]["status"], "stale")
        self.call("resume", 1, "German")
        self.finish(False)
        self.call(*args)
        self.finish(False)
        self.attest("review")
        self.finish(True)


    def completed_assignment(self):
        self.call("init", "Example")
        sibling = self.app.parent / "linked"
        self.git("worktree", "add", "-qb", "feature", sibling)
        folder = Path(self.call("subgoal", "ui", sibling, "Review UI")["context_root"])
        record = folder / "subgoal.md"
        record.write_text(record.read_text().replace("## Status\nactive", "## Status\ncompleted"))
        return sibling

    def test_green_primary_cannot_cover_missing_worker_changes(self):
        sibling = self.completed_assignment()
        check = ("check", "integration", "--", sys.executable, "-B", "check.py")
        extra = sibling / "new module.py"
        extra.write_text("result = 1\n")
        self.call(*check, expected=1)
        self.git("-C", sibling, "add", extra)
        self.call(*check, expected=1)
        self.git("-C", sibling, "commit", "-qm", "worker output")
        self.call(*check, expected=1)
        self.run_tests()
        self.attest("review")
        # An older coordinator could record a green integration check on the untouched base.
        path = self.app / ".mlms/orchestration/run/run.json"
        state = json.loads(path.read_text())
        state["checks"]["integration"] = state["checks"]["tests"]
        path.write_text(json.dumps(state))
        self.finish(False)
        self.git("merge", "--ff-only", "feature")
        self.run_tests()
        self.call(*check)
        self.attest("review")
        self.finish(True)

    def test_integration_rejects_dirty_or_swapped_assignment(self):
        sibling = self.completed_assignment()
        check = ("check", "integration", "--", sys.executable, "-B", "check.py")
        worker = sibling / "app.py"
        worker.write_text("result = 1  # worker change\n")
        self.call(*check, expected=1)
        self.git("-C", sibling, "commit", "-qam", "worker output")
        self.git("-C", sibling, "switch", "--detach", "HEAD^")
        self.call(*check, expected=1)
        self.git("-C", sibling, "switch", "feature")
        self.git("merge", "--ff-only", "feature")
        switched = self.call("check", "integration", "--", "git", "-C", sibling,
                             "switch", "--detach", "HEAD", expected=1)
        self.assertEqual(switched["status"], "stale")
        self.git("-C", sibling, "switch", "feature")
        self.call(*check, expected=1)  # A stale attempt still pins its command.
        self.finish(False)

    def test_approved_arguments_cannot_be_replaced_before_or_after_failure(self):
        plan = self.app.parent / "approved.json"
        plan.write_text(json.dumps({"tests": [sys.executable, "-B", "check.py"]}))
        self.call("init", "Example", "--commands", plan, "--require", "lint", expected=1)
        self.call("init", "Example", "--review-skill", "Review", expected=1)
        self.call("init", "Example", "--commands", plan)
        plan.unlink()
        sibling = self.app.parent / "linked"
        self.git("worktree", "add", "-qb", "feature", sibling)
        self.call("subgoal", "ui", sibling, "Needs integration plan", expected=1)
        self.assertFalse((self.app / ".mlms.sup").exists())
        smoke = ("check", "tests", "--", sys.executable, "-c", "open('../smoke','w').close()")
        self.call(*smoke, expected=1)
        self.failing_tests()
        before = self.snapshot()
        self.call(*smoke, expected=1)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.app.parent / "smoke").exists())
        self.finish(False)
        self.run_tests()
        self.attest("review")
        self.finish(True)

    def test_failed_first_invocation_pins_arguments_without_plan(self):
        self.call("init", "Example")
        self.failing_tests()
        self.call("check", "tests", "--", sys.executable, "--version", expected=1)
        self.assertEqual(self.snapshot()["checks"]["tests"]["status"], "failed")

    def test_missing_wrong_or_modified_evidence_blocks_completion(self):
        self.call("init", "Example", "--review-skill", "profile", "--ui-story")
        self.run_tests()
        for name in ("review", "profile", "ui-story"):
            current = self.snapshot()
            attest = ("attest", name, "passed", "ok", "--source", current["source"],
                      "--cursor", current["cursor"])
            self.call(*attest, expected=1)
            report = self.proof(name, current)
            original = json.loads(report.read_text())
            for field, invalid in (("name", "different"), ("source", "old"), ("cursor", 0),
                                   ("run", "another"), ("outcome", "failed"), ("observations", [])):
                report.write_text(json.dumps({**original, field: invalid}))
                self.call(*attest, expected=1)
            report.write_text(json.dumps(original))
            if name == "ui-story":
                shot = report.with_suffix(".png")
                png = shot.read_bytes()
                shot.unlink()
                self.call(*attest, expected=1)
                shot.write_bytes(b"no image")
                self.call(*attest, expected=1)
                shot.write_bytes(png)
            self.call(*attest)
        self.assertTrue(self.call("preflight")["ready"])
        shot.unlink()
        self.finish(False)
        shot.write_bytes(png)
        report.with_name("profile.json").write_text("{}")
        self.assertEqual(self.snapshot()["checks"]["profile"]["status"], "stale")
        self.finish(False)
        self.attest("profile")
        self.finish(True)

    def test_busy_lock_keeps_failure_and_delivers_rework_once_on_recovery(self):
        self.call("init", "Example")
        self.attest("review")
        args = ("check", "tests", "--", sys.executable, "-c",
                "from pathlib import Path; Path('.mlms/.update-lock').mkdir(); "
                "Path('../launched').open('a').write('x'); raise SystemExit(7)")
        self.call(*args, expected=75)
        pending = self.snapshot()["checks"]["tests"]
        self.assertEqual(pending["status"], "running")
        (self.app / ".mlms/.update-lock").rmdir()
        self.call(*args, expected=1)
        self.finish(False)
        recover = ("recover-check", "tests", pending["attempt"])
        self.call(*recover, "--interrupted", "do not discard a result", expected=1)
        self.call("recover-check", "tests", pending["attempt"] + 1, expected=1)
        result = self.call(*recover, expected=1)
        self.assertEqual(result["exit_code"], 7)
        self.assertEqual(result["notification"]["event"], "rework")
        self.call(*recover, expected=1)
        self.assertEqual((self.app.parent / "launched").read_text(), "x")
        self.assertEqual(len(self.call("status", "--since", pending["attempt"])["notifications"]), 1)
        self.assertEqual(self.snapshot()["checks"]["review"]["status"], "stale")

    def test_pending_success_cannot_pass_after_a_pause(self):
        self.call("init", "Example")
        self.attest("review")
        self.call("check", "tests", "--", sys.executable, "-c",
                  "from pathlib import Path; Path('.mlms/.update-lock').mkdir()", expected=75)
        (self.app / ".mlms/.update-lock").rmdir()
        attempt = self.snapshot()["checks"]["tests"]["attempt"]
        self.call("pause", 1, "Continue?")
        self.call("resume", 1, "Yes")
        result = self.call("recover-check", "tests", attempt, expected=1)
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["status"], "stale")
        self.assertEqual(self.snapshot()["checks"]["review"]["status"], "stale")
        self.finish(False)

    def test_interrupted_owner_requires_an_explicit_stop_and_fresh_review(self):
        self.call("init", "Example")
        self.attest("review")
        # Simulate a wrapper that stopped immediately after persisting its attempt.
        argv = ("check", "tests", "--", sys.executable, "-B", "check.py")
        with subprocess.Popen([sys.executable, "-c", "pass"]) as stopped:
            stopped.wait()
        result = subprocess.run([ROOT / "mlms-lock.sh", self.app, "--", sys.executable,
                                 ROOT / "orchestrate.py", "--locked", self.app, "run", *argv],
                                input=json.dumps({"owner_pid": stopped.pid}), text=True,
                                env=self.env, capture_output=True, check=True)
        recover = ("recover-check", "tests", json.loads(result.stdout)["attempt"])
        self.call(*recover, expected=1)
        self.call(*argv, expected=1)
        event = self.call(*recover, "--interrupted", "Confirmed stop", expected=1)
        self.assertEqual(event["notification"]["event"], "rework")
        self.run_tests()
        self.finish(False)
        self.attest("review")
        self.finish(True)


if __name__ == "__main__":
    unittest.main()
