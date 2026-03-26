from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable


@dataclass(slots=True)
class WaitResult:
    success: bool
    condition: str
    elapsed_ms: float
    reason: str = ""
    payload: dict | None = None


class WaiterTool:
    """统一等待工具。"""

    def wait_until(
        self,
        *,
        condition: str,
        predicate: Callable[[], tuple[bool, dict | None, str]],
        timeout_s: float = 5.0,
        interval_s: float = 0.2,
    ) -> WaitResult:
        started_at = time.perf_counter()
        deadline = time.time() + max(0.1, timeout_s)
        last_reason = ""
        last_payload = None
        while time.time() < deadline:
            passed, payload, reason = predicate()
            if passed:
                return WaitResult(True, condition, (time.perf_counter() - started_at) * 1000, reason, payload)
            last_payload = payload
            last_reason = reason
            time.sleep(max(0.01, interval_s))
        return WaitResult(False, condition, (time.perf_counter() - started_at) * 1000, last_reason or "timeout", last_payload)

    def wait_window_visible(self, hwnd: int | str, timeout_s: float = 5.0, interval_s: float = 0.2) -> WaitResult:
        from tools.window import is_window_visible

        return self.wait_until(
            condition="window_visible",
            timeout_s=timeout_s,
            interval_s=interval_s,
            predicate=lambda: (bool(is_window_visible(hwnd)), {"hwnd": hwnd}, f"visible={is_window_visible(hwnd)}"),
        )

    def wait_image_exists(self, timeout_s: float = 5.0, interval_s: float = 0.2, **kwargs) -> WaitResult:
        from tools.image import find_image_in_window

        return self.wait_until(
            condition="image_exists",
            timeout_s=timeout_s,
            interval_s=interval_s,
            predicate=lambda: ((lambda result: (result.success, {"result": result}, result.reason))(find_image_in_window(**kwargs))),
        )

    def wait_text_exists(self, *, target_text: str, timeout_s: float = 5.0, interval_s: float = 0.2, **kwargs) -> WaitResult:
        from tools.ocr import find_str

        return self.wait_until(
            condition="text_exists",
            timeout_s=timeout_s,
            interval_s=interval_s,
            predicate=lambda: ((lambda result: (result.success, {"result": result}, result.reason))(find_str(target_text=target_text, **kwargs))),
        )

    def wait_region_changed(
        self,
        *,
        hwnd: int | str,
        baseline_frame,
        timeout_s: float = 5.0,
        interval_s: float = 0.2,
        threshold: float = 10.0,
        capture_kwargs: dict | None = None,
    ) -> WaitResult:
        from tools.assertion import AssertionTool
        from tools.image import capture_window

        assertion_tool = AssertionTool()
        capture_options = capture_kwargs or {}

        def predicate():
            current_frame = capture_window(hwnd=hwnd, **capture_options)
            result = assertion_tool.assert_region_changed(before_frame=baseline_frame, after_frame=current_frame, threshold=threshold)
            return result.passed, {"result": result, "frame": current_frame}, result.detail

        return self.wait_until(condition="region_changed", timeout_s=timeout_s, interval_s=interval_s, predicate=predicate)
