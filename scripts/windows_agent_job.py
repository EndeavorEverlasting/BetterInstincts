"""Windows Job Object supervision for one bounded Codex agent process tree.

Assign a SUSPENDED launcher to a private Job Object, then resume the
main thread and feed the prompt. Game startup must occur outside this job.
Never terminate this job while a Sims process belongs to it; preserve saves.
"""
from __future__ import annotations

from dataclasses import dataclass
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

from scripts.smart_start import read_game_processes
from scripts.activity_control import require_permit, status as activity_status

CREATE_SUSPENDED = 0x00000004
PROCESS_SET_QUOTA = 0x0100
PROCESS_TERMINATE = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
THREAD_SUSPEND_RESUME = 0x0002
TH32CS_SNAPTHREAD = 0x00000004


class AgentJobError(RuntimeError):
    pass


@dataclass(frozen=True)
class AgentRun:
    returncode: int
    timed_out: bool
    process_tree_supervised: bool


class WindowsJob:
    def __init__(self) -> None:
        if sys.platform != "win32":
            raise AgentJobError("WINDOWS_JOB_OBJECT_REQUIRED")
        import ctypes
        from ctypes import wintypes

        self.ctypes = ctypes
        self.wt = wintypes
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        k = self.k

        k.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        k.AssignProcessToJobObject.restype = wintypes.BOOL
        k.IsProcessInJob.argtypes = [
            wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
        k.IsProcessInJob.restype = wintypes.BOOL
        k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.OpenProcess.restype = wintypes.HANDLE
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.CloseHandle.restype = wintypes.BOOL
        k.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        k.TerminateJobObject.restype = wintypes.BOOL
        self.handle = k.CreateJobObjectW(None, None)
        if not self.handle:
            raise AgentJobError("JOB_CREATE_FAILED")
        self.closed = False
        self.protected_game = False

    def _open_process(self, pid: int, access: int):
        handle = self.k.OpenProcess(access, False, pid)
        if not handle:
            raise AgentJobError("JOB_PROCESS_OPEN_FAILED")
        return handle

    def assign(self, pid: int) -> None:
        h = self._open_process(
            pid, PROCESS_SET_QUOTA | PROCESS_TERMINATE |
            PROCESS_QUERY_LIMITED_INFORMATION)
        try:
            if not self.k.AssignProcessToJobObject(self.handle, h):
                raise AgentJobError("PROCESS_TREE_JOB_ASSIGNMENT_FAILED")
        finally:
            self.k.CloseHandle(h)

    def contains(self, pid: int) -> bool:
        h = self._open_process(pid, PROCESS_QUERY_LIMITED_INFORMATION)
        try:
            result = self.wt.BOOL()
            if not self.k.IsProcessInJob(h, self.handle,
                                         self.ctypes.byref(result)):
                raise AgentJobError("JOB_MEMBERSHIP_UNVERIFIED")
            return bool(result.value)
        finally:
            self.k.CloseHandle(h)

    def assert_no_game_member(self, game_inventory) -> None:
        for game in game_inventory():
            if self.contains(game.pid):
                self.protected_game = True
                # The job never has kill-on-close; preserve the game process.
                raise AgentJobError("GAME_IN_AGENT_JOB_SAVE_PROTECTION_HOLD")

    def terminate(self) -> None:
        if self.protected_game:
            raise AgentJobError("GAME_IN_AGENT_JOB_CANNOT_TERMINATE")
        if not self.k.TerminateJobObject(self.handle, 124):
            raise AgentJobError("AGENT_JOB_TREE_TERMINATION_FAILED")

    def close(self) -> None:
        if not self.closed:
            self.k.CloseHandle(self.handle)
            self.closed = True


def _resume_suspended_primary(pid: int) -> None:
    """Resume the only initial thread AFTER the process was job-assigned."""
    import ctypes
    from ctypes import wintypes

    class ThreadEntry(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ThreadID", wintypes.DWORD),
            ("th32OwnerProcessID", wintypes.DWORD),
            ("tpBasePri", wintypes.LONG),
            ("tpDeltaPri", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
        ]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.Thread32First.argtypes = [wintypes.HANDLE, ctypes.POINTER(ThreadEntry)]
    k.Thread32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(ThreadEntry)]
    k.OpenThread.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.OpenThread.restype = wintypes.HANDLE
    k.ResumeThread.argtypes = [wintypes.HANDLE]
    k.ResumeThread.restype = wintypes.DWORD
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    snapshot = k.CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0)
    if not snapshot or snapshot == ctypes.c_void_p(-1).value:
        raise AgentJobError("SUSPENDED_PRIMARY_THREAD_NOT_OBSERVED")
    try:
        entry = ThreadEntry()
        entry.dwSize = ctypes.sizeof(ThreadEntry)
        found = []
        ok = k.Thread32First(snapshot, ctypes.byref(entry))
        while ok:
            if entry.th32OwnerProcessID == pid:
                found.append(int(entry.th32ThreadID))
            ok = k.Thread32Next(snapshot, ctypes.byref(entry))
        if len(found) != 1:
            raise AgentJobError("SUSPENDED_PRIMARY_THREAD_AMBIGUOUS")
        thread = k.OpenThread(THREAD_SUSPEND_RESUME, False, found[0])
        if not thread:
            raise AgentJobError("SUSPENDED_PRIMARY_THREAD_OPEN_FAILED")
        try:
            prior = k.ResumeThread(thread)
            if prior != 1:
                raise AgentJobError("SUSPENDED_PRIMARY_THREAD_RESUME_FAILED")
        finally:
            k.CloseHandle(thread)
    finally:
        k.CloseHandle(snapshot)


def _wait_or_stop(
    proc, prompt: bytes, timeout: int, *, stopped, clock=time.monotonic,
) -> str:
    """Cooperatively poll the durable stop latch without killing the game.

    Re-entering Popen.communicate after TimeoutExpired is supported by Python;
    never resend the prompt on subsequent attempts.
    """
    began = clock()
    pending = prompt
    while True:
        if stopped():
            return "STOP"
        remaining = timeout - (clock() - began)
        if remaining <= 0:
            return "TIMEOUT"
        try:
            proc.communicate(input=pending, timeout=min(1.0, remaining))
            return "EXIT"
        except subprocess.TimeoutExpired:
            pending = None


def run_agent_job(
    executable: Path, root: Path, prompt: bytes, timeout: int,
    *, spawn=subprocess.Popen, job_factory=WindowsJob,
    resume=_resume_suspended_primary,
    game_inventory=read_game_processes,
) -> AgentRun:
    if sys.platform != "win32":
        raise AgentJobError("WINDOWS_JOB_OBJECT_REQUIRED")
    if type(timeout) is not int or not 1 <= timeout <= 3600:
        raise AgentJobError("AGENT_BUDGET_INVALID")
    # Unlike a successful Save As, emergency automation stop does not depend
    # on any game process, save catalog or foreground window being available.
    require_permit(root)
    job = job_factory()
    proc = None
    try:
        proc = spawn(
            [str(executable), "exec", "-"], cwd=root, stdin=subprocess.PIPE,
            creationflags=CREATE_SUSPENDED,
        )
        job.assign(proc.pid)
        job.assert_no_game_member(game_inventory)
        require_permit(root)
        resume(proc.pid)
        outcome = _wait_or_stop(
            proc, prompt, timeout,
            stopped=lambda: activity_status(root)["state"] != "RUN_PERMITTED",
        )
        # Protect any Sims process accidentally attached to this job before
        # ending descendants. A stop signal never authorizes a game kill.
        job.assert_no_game_member(game_inventory)
        job.terminate()
        if outcome == "EXIT":
            return AgentRun(proc.returncode, False, True)
        proc.wait(timeout=10)
        if outcome == "STOP":
            return AgentRun(125, False, True)
        return AgentRun(124, True, True)
    finally:
        if proc is not None and proc.poll() is None:
            # Do not silently kill a game accidentally attached to this job.
            try:
                job.assert_no_game_member(game_inventory)
                job.terminate()
                proc.wait(timeout=10)
            except (AgentJobError, subprocess.TimeoutExpired, OSError):
                pass
        job.close()
