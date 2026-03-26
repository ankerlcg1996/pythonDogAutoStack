from __future__ import annotations

import csv
import io
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class ProcessInfo:
    pid: int
    name: str
    session_name: str = ""
    session_num: int | None = None
    mem_usage: str = ""
    window_hwnds: list[int] | None = None


@dataclass(slots=True)
class ProcessLaunchResult:
    success: bool
    pid: int | None = None
    reason: str = ""
    process: subprocess.Popen | None = None


class ProcessTool:
    """进程管理工具。"""

    def list_processes(self, name: str | None = None) -> list[ProcessInfo]:
        result = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, check=False, encoding="utf-8", errors="ignore")
        rows = csv.reader(io.StringIO(result.stdout))
        processes: list[ProcessInfo] = []
        for row in rows:
            if len(row) < 5:
                continue
            process = ProcessInfo(pid=int(row[1]), name=row[0], session_name=row[2], session_num=int(row[3]), mem_usage=row[4])
            if name and name.lower() not in process.name.lower():
                continue
            processes.append(process)
        return processes

    def find_processes(self, name: str) -> list[ProcessInfo]:
        return self.list_processes(name=name)

    def start_process(self, command: list[str] | str, *, cwd: str | Path | None = None, shell: bool = False) -> ProcessLaunchResult:
        process = subprocess.Popen(command, cwd=str(cwd) if cwd is not None else None, shell=shell)
        return ProcessLaunchResult(success=True, pid=process.pid, process=process)

    def terminate_process(self, pid: int, *, force: bool = False) -> bool:
        command = ["taskkill", "/pid", str(pid)]
        if force:
            command.append("/f")
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        return result.returncode == 0

    def wait_for_process(self, *, name: str | None = None, pid: int | None = None, timeout_s: float = 10.0, interval_s: float = 0.5) -> ProcessInfo | None:
        deadline = time.time() + max(0.1, timeout_s)
        while time.time() < deadline:
            processes = self.list_processes(name=name) if name is not None else self.list_processes()
            for process in processes:
                if pid is not None and process.pid != pid:
                    continue
                return process
            time.sleep(max(0.05, interval_s))
        return None

    def get_process_window_hwnds(self, pid: int) -> list[int]:
        from tools.window import enum_windows_by_pid

        return [window.hwnd for window in enum_windows_by_pid(pid, include_children=True)]
