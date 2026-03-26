from __future__ import annotations

import logging
import threading

logger = logging.getLogger("workflow.flow_signal")


class FlowSignal:
    """Thread-safe signal for controlling FlowRunner execution."""

    def __init__(self) -> None:
        self._run_event = threading.Event()
        self._run_event.set()
        self._stop_event = threading.Event()
        self._paused_step: str | None = None

    def pause(self) -> None:
        self._run_event.clear()

    def resume(self) -> None:
        self._paused_step = None
        self._run_event.set()

    def stop(self) -> None:
        self._stop_event.set()
        self._run_event.set()

    @property
    def is_paused(self) -> bool:
        return not self._run_event.is_set()

    @property
    def is_stopped(self) -> bool:
        return self._stop_event.is_set()

    @property
    def paused_step(self) -> str | None:
        return self._paused_step

    def _wait_if_paused(self, step_name: str) -> bool:
        if self._stop_event.is_set():
            return False
        if not self._run_event.is_set():
            self._paused_step = step_name
            logger.info("flow paused at step '%s', waiting for resume signal", step_name)
        self._run_event.wait()
        return not self._stop_event.is_set()

