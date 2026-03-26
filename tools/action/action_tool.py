from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from core.retry import RetryExecutor, RetryPolicy


@dataclass(slots=True)
class ActionExecutionResult:
    success: bool
    action: str
    hwnd: int | None
    mode: str
    point: tuple[int, int] | None = None
    reason: str = ""
    elapsed_ms: float = 0.0


class ActionTool:
    """鼠标动作执行工具，后台优先，不主动抢占用户桌面。"""

    def __init__(self) -> None:
        self._win32api = None
        self._win32con = None
        self._win32gui = None
        self._pydirectinput = None

    def _load_win32api(self):
        if self._win32api is None:
            import win32api

            self._win32api = win32api
        return self._win32api

    def _load_win32con(self):
        if self._win32con is None:
            import win32con

            self._win32con = win32con
        return self._win32con

    def _load_win32gui(self):
        if self._win32gui is None:
            import win32gui

            self._win32gui = win32gui
        return self._win32gui

    def _load_pydirectinput(self):
        if self._pydirectinput is None:
            import pydirectinput

            pydirectinput.FAILSAFE = False
            pydirectinput.PAUSE = 0.0
            self._pydirectinput = pydirectinput
        return self._pydirectinput

    def _normalize_hwnd(self, hwnd: int | str | None) -> int | None:
        if hwnd is None:
            return None
        if isinstance(hwnd, str):
            normalized = hwnd.strip().lower()
            if normalized.startswith("0x"):
                return int(normalized, 16)
            return int(normalized, 10)
        return int(hwnd)

    def _screen_to_client(self, hwnd: int, point: tuple[int, int]) -> tuple[int, int]:
        win32gui = self._load_win32gui()
        return win32gui.ScreenToClient(hwnd, point)

    def _make_lparam(self, point: tuple[int, int]) -> int:
        return (point[1] << 16) | (point[0] & 0xFFFF)

    def _background_click(self, hwnd: int, point: tuple[int, int], button: str, repeat: int) -> None:
        win32api = self._load_win32api()
        win32con = self._load_win32con()
        client_point = self._screen_to_client(hwnd, point)
        lparam = self._make_lparam(client_point)
        if button == "left":
            down_msg = win32con.WM_LBUTTONDOWN
            up_msg = win32con.WM_LBUTTONUP
            wparam = win32con.MK_LBUTTON
        elif button == "right":
            down_msg = win32con.WM_RBUTTONDOWN
            up_msg = win32con.WM_RBUTTONUP
            wparam = win32con.MK_RBUTTON
        else:
            raise ValueError(f"unsupported mouse button: {button}")
        for _ in range(max(1, repeat)):
            win32api.PostMessage(hwnd, down_msg, wparam, lparam)
            time.sleep(0.02)
            win32api.PostMessage(hwnd, up_msg, 0, lparam)

    def _foreground_click(self, point: tuple[int, int], button: str, repeat: int) -> None:
        pydirectinput = self._load_pydirectinput()
        pydirectinput.click(x=point[0], y=point[1], clicks=max(1, repeat), button=button)

    def _foreground_move(self, point: tuple[int, int], duration_s: float) -> None:
        pydirectinput = self._load_pydirectinput()
        pydirectinput.moveTo(point[0], point[1], duration=max(0.0, duration_s))

    def _foreground_drag(self, start_point: tuple[int, int], end_point: tuple[int, int], button: str, duration_s: float) -> None:
        pydirectinput = self._load_pydirectinput()
        pydirectinput.moveTo(start_point[0], start_point[1], duration=0.0)
        pydirectinput.dragTo(end_point[0], end_point[1], duration=max(0.0, duration_s), button=button)

    def _foreground_scroll(self, clicks: int) -> None:
        pydirectinput = self._load_pydirectinput()
        pydirectinput.scroll(clicks)

    def focus_window(self, hwnd: int | str) -> ActionExecutionResult:
        from tools.window import restore_window, set_topmost, unset_topmost

        normalized_hwnd = self._normalize_hwnd(hwnd)
        started_at = time.perf_counter()
        restore_window(normalized_hwnd)
        set_topmost(normalized_hwnd)
        unset_topmost(normalized_hwnd)
        return ActionExecutionResult(
            success=True,
            action="focus_window",
            hwnd=normalized_hwnd,
            mode="window",
            elapsed_ms=(time.perf_counter() - started_at) * 1000,
        )

    def click_at(
        self,
        *,
        x: int,
        y: int,
        hwnd: int | str | None = None,
        button: str = "left",
        repeat: int = 1,
        mode: str = "auto",
        allow_foreground_fallback: bool = False,
        retry_policy: RetryPolicy | None = None,
        verify: Callable[[], bool] | None = None,
    ) -> ActionExecutionResult:
        normalized_hwnd = self._normalize_hwnd(hwnd)
        actual_mode = "background" if mode == "auto" and normalized_hwnd else mode
        started_at = time.perf_counter()

        def run_once(_state):
            try:
                if actual_mode == "background":
                    if normalized_hwnd is None:
                        raise ValueError("background mode requires hwnd")
                    self._background_click(normalized_hwnd, (x, y), button, repeat)
                elif actual_mode == "foreground":
                    self._foreground_click((x, y), button, repeat)
                elif actual_mode == "auto":
                    self._foreground_click((x, y), button, repeat)
                else:
                    raise ValueError(f"unsupported action mode: {mode}")
            except Exception as exc:
                return ActionExecutionResult(False, "click_at", normalized_hwnd, actual_mode, (x, y), str(exc))
            if verify is not None and not verify():
                return ActionExecutionResult(False, "click_at", normalized_hwnd, actual_mode, (x, y), "verify callback returned False")
            return ActionExecutionResult(True, "click_at", normalized_hwnd, actual_mode, (x, y))

        executor = RetryExecutor[ActionExecutionResult](retry_policy or RetryPolicy(max_attempts=1, retry_delay=0.0))
        result = executor.run(run_once, lambda current: current.success)
        if not result.success and actual_mode == "background" and allow_foreground_fallback:
            try:
                self._foreground_click((x, y), button, repeat)
                result = ActionExecutionResult(True, "click_at", normalized_hwnd, "foreground", (x, y))
            except Exception as exc:
                result = ActionExecutionResult(False, "click_at", normalized_hwnd, "foreground", (x, y), str(exc))
        result.elapsed_ms = (time.perf_counter() - started_at) * 1000
        return result

    def double_click_at(self, **kwargs) -> ActionExecutionResult:
        kwargs["repeat"] = 2
        return self.click_at(**kwargs)

    def right_click_at(self, **kwargs) -> ActionExecutionResult:
        kwargs["button"] = "right"
        return self.click_at(**kwargs)

    def move_mouse_to(self, *, x: int, y: int, duration_s: float = 0.0) -> ActionExecutionResult:
        started_at = time.perf_counter()
        self._foreground_move((x, y), duration_s)
        return ActionExecutionResult(True, "move_mouse_to", None, "foreground", (x, y), elapsed_ms=(time.perf_counter() - started_at) * 1000)

    def drag_to(
        self,
        *,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        button: str = "left",
        duration_s: float = 0.15,
    ) -> ActionExecutionResult:
        started_at = time.perf_counter()
        self._foreground_drag((start_x, start_y), (end_x, end_y), button, duration_s)
        return ActionExecutionResult(True, "drag_to", None, "foreground", (end_x, end_y), elapsed_ms=(time.perf_counter() - started_at) * 1000)

    def scroll(self, *, clicks: int) -> ActionExecutionResult:
        started_at = time.perf_counter()
        self._foreground_scroll(clicks)
        return ActionExecutionResult(True, "scroll", None, "foreground", reason=f"clicks={clicks}", elapsed_ms=(time.perf_counter() - started_at) * 1000)


_DEFAULT_TOOL = ActionTool()


def click_at(**kwargs) -> ActionExecutionResult:
    return _DEFAULT_TOOL.click_at(**kwargs)


def double_click_at(**kwargs) -> ActionExecutionResult:
    return _DEFAULT_TOOL.double_click_at(**kwargs)


def right_click_at(**kwargs) -> ActionExecutionResult:
    return _DEFAULT_TOOL.right_click_at(**kwargs)


def move_mouse_to(**kwargs) -> ActionExecutionResult:
    return _DEFAULT_TOOL.move_mouse_to(**kwargs)


def drag_to(**kwargs) -> ActionExecutionResult:
    return _DEFAULT_TOOL.drag_to(**kwargs)


def scroll(**kwargs) -> ActionExecutionResult:
    return _DEFAULT_TOOL.scroll(**kwargs)


def focus_window(hwnd: int | str) -> ActionExecutionResult:
    return _DEFAULT_TOOL.focus_window(hwnd)
