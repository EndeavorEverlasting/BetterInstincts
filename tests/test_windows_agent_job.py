"""Source-only Windows Job Object process-tree supervision regressions.

These injected fakes do not certify Windows kernel Job assignment; the exact
Win32 Codex .cmd/child tree must still be tested on the target host.
"""
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from scripts import windows_agent_job as jobs


class FakeProcess:
    pid = 777
    returncode = 0

    def __init__(self, *, timeout=False):
        self.timeout = timeout
        self.events = []
        self.finished = False

    def communicate(self, *, input, timeout):
        self.events.append(("communicate", input, timeout))
        if self.timeout:
            raise subprocess.TimeoutExpired(["codex"], timeout)
        self.finished = True
        return (None, None)

    def poll(self):
        return self.returncode if self.finished else None

    def wait(self, timeout):
        self.events.append(("wait", timeout))
        self.finished = True
        return self.returncode


class FakeJob:
    def __init__(self, *, contains_game=False):
        self.events = []
        self.contains_game = contains_game
        self.closed = False
        self.terminated = False

    def assign(self, pid):
        self.events.append(("assign", pid))

    def assert_no_game_member(self, inventory):
        self.events.append(("check_game",))
        inventory()
        if self.contains_game:
            raise jobs.AgentJobError("GAME_IN_AGENT_JOB_SAVE_PROTECTION_HOLD")

    def terminate(self):
        self.events.append(("terminate",))
        if self.contains_game:
            raise jobs.AgentJobError("GAME_IN_AGENT_JOB_CANNOT_TERMINATE")
        self.terminated = True

    def close(self):
        self.closed = True
        self.events.append(("close",))


class WindowsAgentJobTests(unittest.TestCase):
    def run_job(self, job, proc, *, resume=None):
        starts = []
        def spawn(argv, **kwargs):
            starts.append((argv, kwargs))
            return proc
        calls = []
        def do_resume(pid):
            calls.append(("resume", pid))
            self.assertEqual(job.events[0], ("assign", 777))
        with patch.object(jobs.sys, "platform", "win32"):
            try:
                result = jobs.run_agent_job(
                    Path("C:/tools/codex.cmd"), Path("C:/BetterInstincts"),
                    b"private task", 3600, spawn=spawn,
                    job_factory=lambda: job,
                    resume=resume or do_resume,
                    game_inventory=lambda: (),
                )
            finally:
                self.assertTrue(job.closed)
        self.assertEqual(starts[0][1]["creationflags"], jobs.CREATE_SUSPENDED)
        self.assertEqual(starts[0][1]["stdin"], subprocess.PIPE)
        self.assertEqual(starts[0][0][-2:], ["exec", "-"])
        return result, calls

    def test_supervised_success_stops_straggler_descendants(self):
        job, process = FakeJob(), FakeProcess()
        result, calls = self.run_job(job, process)
        self.assertEqual(result, jobs.AgentRun(0, False, True))
        self.assertEqual(calls, [("resume", 777)])
        self.assertIn(("communicate", b"private task", 1.0), process.events)
        self.assertTrue(job.terminated)
        self.assertLess(job.events.index(("assign", 777)),
                        job.events.index(("terminate",)))

    def test_timeout_terminates_only_admitted_agent_job(self):
        job, process = FakeJob(), FakeProcess(timeout=True)
        with patch.object(jobs, "_wait_or_stop", return_value="TIMEOUT"):
            result, _ = self.run_job(job, process)
        self.assertEqual(result, jobs.AgentRun(124, True, True))
        self.assertTrue(job.terminated)
        self.assertTrue(process.finished)

    def test_stop_latch_terminates_only_admitted_agent_job(self):
        job, process = FakeJob(), FakeProcess(timeout=True)
        with patch.object(jobs, "_wait_or_stop", return_value="STOP"):
            result, _ = self.run_job(job, process)
        self.assertEqual(result, jobs.AgentRun(125, False, True))
        self.assertTrue(job.terminated)
        self.assertTrue(process.finished)

    def test_stop_poll_reacts_without_waiting_for_hour(self):
        process = FakeProcess(timeout=True)
        self.assertEqual(
            jobs._wait_or_stop(
                process, b"prompt", 3600,
                stopped=lambda: bool(process.events),
                clock=lambda: 10.0,
            ),
            "STOP",
        )
        self.assertEqual(len(process.events), 1)
        self.assertEqual(process.events[0], ("communicate", b"prompt", 1.0))

    def test_game_member_holds_and_does_not_kill_process_tree(self):
        job = FakeJob(contains_game=True)
        process = FakeProcess()
        with self.assertRaisesRegex(jobs.AgentJobError,
                                    "GAME_IN_AGENT_JOB_SAVE_PROTECTION_HOLD"):
            self.run_job(job, process)
        self.assertFalse(job.terminated)
        self.assertTrue(job.closed)

    def test_agent_cannot_launch_unbounded_or_on_nonwindows_host(self):
        with patch.object(jobs.sys, "platform", "win32"):
            with self.assertRaisesRegex(jobs.AgentJobError, "AGENT_BUDGET_INVALID"):
                jobs.run_agent_job(Path("codex.cmd"), Path("."), b"prompt", 3601)
        with patch.object(jobs.sys, "platform", "linux"):
            with self.assertRaisesRegex(jobs.AgentJobError, "WINDOWS_JOB_OBJECT_REQUIRED"):
                jobs.run_agent_job(Path("codex.cmd"), Path("."), b"prompt", 300)

    def test_real_job_object_never_enables_kill_on_handle_close(self):
        # A fail-open kill-on-close could terminate a protected Sims descendant
        # without a membership readback; the source must not request that flag.
        from inspect import getsource
        raw = getsource(jobs.WindowsJob)
        self.assertNotIn("JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE", raw)
        self.assertIn("GAME_IN_AGENT_JOB_SAVE_PROTECTION_HOLD", raw)


if __name__ == "__main__":
    unittest.main()
