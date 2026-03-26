from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Callable, Any


@dataclass(slots=True)
class ManagedThread:
    name: str
    thread: threading.Thread
    metadata: dict[str, Any] = field(default_factory=dict)


class ThreadRegistry:
    """Lightweight registry for framework-managed worker threads."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._threads: dict[str, ManagedThread] = {}

    def create(
        self,
        name: str,
        target: Callable[..., Any],
        *args: Any,
        daemon: bool = True,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> ManagedThread:
        thread = threading.Thread(name=name, target=target, args=args, kwargs=kwargs, daemon=daemon)
        managed = ManagedThread(name=name, thread=thread, metadata=metadata or {})
        with self._lock:
            self._threads[name] = managed
        return managed

    def get(self, name: str) -> ManagedThread | None:
        with self._lock:
            return self._threads.get(name)

    def list(self) -> list[ManagedThread]:
        with self._lock:
            return list(self._threads.values())

    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "name": item.name,
                    "alive": item.thread.is_alive(),
                    "daemon": item.thread.daemon,
                    "metadata": dict(item.metadata),
                }
                for item in self._threads.values()
            ]


__all__ = ["ManagedThread", "ThreadRegistry"]
