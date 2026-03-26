from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from core.threading import TaskManager


@dataclass(slots=True)
class TaskSnapshot:
    name: str
    is_alive: bool
    is_paused: bool
    is_stopped: bool
    paused_step: str | None = None


class TaskTool:
    """对 core.threading.TaskManager 的工程化封装。"""

    def __init__(self, project_root: str | Path | None = None, manager: TaskManager | None = None) -> None:
        self.project_root = Path(project_root or Path.cwd()).resolve()
        self.manager = manager or TaskManager(self.project_root)

    def create_task(
        self,
        name: str,
        target: Callable[..., Any],
        *,
        args: tuple[Any, ...] = (),
        kwargs: dict[str, Any] | None = None,
        pass_runtime_objects: bool = False,
    ) -> threading.Thread:
        call_kwargs = kwargs or {}

        if pass_runtime_objects:
            wrapped_target = target
        else:
            def wrapped_target(_flow_context, _flow_signal):
                return target(*args, **call_kwargs)

        handle = self.manager.create_task(name=name, target=wrapped_target)
        return handle.thread

    def start_task(self, name: str) -> None:
        self.manager.start(name)

    def pause_task(self, name: str) -> None:
        self.manager.pause(name)

    def resume_task(self, name: str) -> None:
        self.manager.resume(name)

    def stop_task(self, name: str) -> None:
        self.manager.stop(name)

    def snapshot(self) -> list[TaskSnapshot]:
        snapshots: list[TaskSnapshot] = []
        for item in self.manager.snapshot():
            snapshots.append(
                TaskSnapshot(
                    name=item["name"],
                    is_alive=bool(item["alive"]),
                    is_paused=bool(item["paused"]),
                    is_stopped=bool(item["stopped"]),
                    paused_step=item.get("paused_step"),
                )
            )
        return snapshots
