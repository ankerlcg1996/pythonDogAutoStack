from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Any

from core.context import FlowContext
from core.threading.flow_signal import FlowSignal
from core.threading.thread_registry import ManagedThread, ThreadRegistry


@dataclass(slots=True)
class TaskHandle:
    name: str
    signal: FlowSignal
    managed_thread: ManagedThread
    context: FlowContext


class TaskManager:
    """Framework-level task manager for multiple automation flows."""

    def __init__(self, project_root: Path | None = None, registry: ThreadRegistry | None = None) -> None:
        self.project_root = project_root
        self.registry = registry or ThreadRegistry()
        self._handles: dict[str, TaskHandle] = {}

    def create_task(
        self,
        name: str,
        target: Callable[[FlowContext, FlowSignal], Any],
        *,
        context: FlowContext | None = None,
        daemon: bool = True,
        metadata: dict[str, Any] | None = None,
    ) -> TaskHandle:
        flow_signal = FlowSignal()
        flow_context = context or FlowContext()
        if self.project_root is not None:
            flow_context.shared.setdefault("project_root", str(self.project_root))

        managed = self.registry.create(
            name,
            target,
            flow_context,
            flow_signal,
            daemon=daemon,
            metadata=metadata,
        )
        handle = TaskHandle(name=name, signal=flow_signal, managed_thread=managed, context=flow_context)
        self._handles[name] = handle
        return handle

    def start(self, name: str) -> None:
        handle = self._handles[name]
        if not handle.managed_thread.thread.is_alive():
            handle.managed_thread.thread.start()

    def pause(self, name: str) -> None:
        self._handles[name].signal.pause()

    def resume(self, name: str) -> None:
        self._handles[name].signal.resume()

    def stop(self, name: str) -> None:
        self._handles[name].signal.stop()

    def snapshot(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for name, handle in self._handles.items():
            items.append(
                {
                    "name": name,
                    "alive": handle.managed_thread.thread.is_alive(),
                    "paused": handle.signal.is_paused,
                    "stopped": handle.signal.is_stopped,
                    "context": handle.context.shared.snapshot(),
                }
            )
        return items
