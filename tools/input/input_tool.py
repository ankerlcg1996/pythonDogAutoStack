from __future__ import annotations

"""Windows 输入工具，优先支持后台输入。"""

import ctypes
import time
from dataclasses import dataclass
from typing import Literal


InputMode = Literal["auto", "background", "foreground"]


@dataclass(slots=True)
class InputActionResult:
    """描述一次输入动作的执行结果。"""

    success: bool
    action: str
    mode: str
    hwnd: int | None
    detail: str = ""
    reason: str = ""


class InputTool:
    """Windows 输入封装，优先采用后台输入，不抢占用户鼠标。"""

    _KEY_ALIASES = {
        "enter": "return",
        "esc": "escape",
        "ctrl": "control",
        "del": "delete",
        "ins": "insert",
        "pgup": "pageup",
        "pgdn": "pagedown",
        "win": "lwin",
        "cmd": "lwin",
    }

    _VK_NAME_MAP = {
        "backspace": 0x08,
        "tab": 0x09,
        "clear": 0x0C,
        "return": 0x0D,
        "shift": 0x10,
        "control": 0x11,
        "menu": 0x12,
        "pause": 0x13,
        "capslock": 0x14,
        "escape": 0x1B,
        "space": 0x20,
        "pageup": 0x21,
        "pagedown": 0x22,
        "end": 0x23,
        "home": 0x24,
        "left": 0x25,
        "up": 0x26,
        "right": 0x27,
        "down": 0x28,
        "select": 0x29,
        "print": 0x2A,
        "execute": 0x2B,
        "snapshot": 0x2C,
        "insert": 0x2D,
        "delete": 0x2E,
        "help": 0x2F,
        "lwin": 0x5B,
        "rwin": 0x5C,
        "apps": 0x5D,
        "numpad0": 0x60,
        "numpad1": 0x61,
        "numpad2": 0x62,
        "numpad3": 0x63,
        "numpad4": 0x64,
        "numpad5": 0x65,
        "numpad6": 0x66,
        "numpad7": 0x67,
        "numpad8": 0x68,
        "numpad9": 0x69,
        "multiply": 0x6A,
        "add": 0x6B,
        "separator": 0x6C,
        "subtract": 0x6D,
        "decimal": 0x6E,
        "divide": 0x6F,
        "numlock": 0x90,
        "scrolllock": 0x91,
        "lshift": 0xA0,
        "rshift": 0xA1,
        "lcontrol": 0xA2,
        "rcontrol": 0xA3,
        "lmenu": 0xA4,
        "rmenu": 0xA5,
    }

    def __init__(self) -> None:
        """初始化懒加载依赖，降低常规导入开销。"""
        self._win32api = None
        self._win32con = None
        self._win32gui = None
        self._pydirectinput = None
        self._user32 = ctypes.windll.user32

    def _load_win32api(self):
        """按需加载 win32api。"""
        if self._win32api is None:
            import win32api

            self._win32api = win32api
        return self._win32api

    def _load_win32con(self):
        """按需加载 win32con。"""
        if self._win32con is None:
            import win32con

            self._win32con = win32con
        return self._win32con

    def _load_win32gui(self):
        """按需加载 win32gui。"""
        if self._win32gui is None:
            import win32gui

            self._win32gui = win32gui
        return self._win32gui

    def _load_pydirectinput(self):
        """按需加载 pydirectinput。"""
        if self._pydirectinput is None:
            import pydirectinput

            pydirectinput.FAILSAFE = False
            pydirectinput.PAUSE = 0
            self._pydirectinput = pydirectinput
        return self._pydirectinput

    def _normalize_hwnd(self, hwnd: int | str | None) -> int | None:
        """标准化窗口句柄。"""
        if hwnd is None:
            return None
        if isinstance(hwnd, str):
            value = hwnd.strip().lower()
            base = 16 if value.startswith("0x") else 10
            hwnd = int(value, base)
        hwnd = int(hwnd)
        if hwnd <= 0:
            raise ValueError(f"无效窗口句柄: {hwnd}")
        win32gui = self._load_win32gui()
        if not win32gui.IsWindow(hwnd):
            raise ValueError(f"窗口句柄不存在: {hwnd}")
        return hwnd

    def _normalize_mode(self, mode: InputMode) -> InputMode:
        """标准化输入模式。"""
        normalized = str(mode).strip().lower()
        if normalized not in {"auto", "background", "foreground"}:
            raise ValueError(f"不支持的输入模式: {mode}")
        return normalized  # type: ignore[return-value]

    def _normalize_key(self, key: str) -> str:
        """标准化按键名称。"""
        normalized = str(key).strip().lower().replace(" ", "")
        return self._KEY_ALIASES.get(normalized, normalized)

    def _get_vk_code(self, key: str) -> int:
        """将按键名称转换为虚拟键码。"""
        normalized = self._normalize_key(key)
        if normalized in self._VK_NAME_MAP:
            return self._VK_NAME_MAP[normalized]
        if len(normalized) == 1:
            if normalized.isalpha():
                return ord(normalized.upper())
            if normalized.isdigit():
                return ord(normalized)
            vk_scan = self._user32.VkKeyScanW(ord(normalized))
            if vk_scan != -1:
                return vk_scan & 0xFF
        if normalized.startswith("f") and normalized[1:].isdigit():
            index = int(normalized[1:])
            if 1 <= index <= 24:
                return 0x6F + index
        raise ValueError(f"不支持的按键名称: {key}")

    def _build_key_lparam(self, vk_code: int, is_key_up: bool) -> int:
        """构建后台键盘消息所需的 lParam。"""
        win32api = self._load_win32api()
        scan_code = win32api.MapVirtualKey(vk_code, 0)
        lparam = 1 | (scan_code << 16)
        if is_key_up:
            lparam |= 1 << 30
            lparam |= 1 << 31
        return lparam

    def _background_key_event(self, hwnd: int, key: str, is_key_up: bool) -> None:
        """向指定窗口发送后台键盘按下或抬起消息。"""
        win32api = self._load_win32api()
        win32con = self._load_win32con()

        vk_code = self._get_vk_code(key)
        message = win32con.WM_KEYUP if is_key_up else win32con.WM_KEYDOWN
        lparam = self._build_key_lparam(vk_code, is_key_up)
        win32api.PostMessage(hwnd, message, vk_code, lparam)

    def _background_send_text(self, hwnd: int, text: str, interval_s: float) -> None:
        """通过后台消息发送文本内容。"""
        win32api = self._load_win32api()
        win32con = self._load_win32con()

        for char in text:
            win32api.PostMessage(hwnd, win32con.WM_CHAR, ord(char), 0)
            if interval_s > 0:
                time.sleep(interval_s)

    def _foreground_write(self, text: str, interval_s: float) -> None:
        """通过 pydirectinput 在前台输入文本。"""
        pydirectinput = self._load_pydirectinput()
        pydirectinput.write(text, interval=max(interval_s, 0.0))

    def _foreground_press(self, key: str, presses: int, interval_s: float) -> None:
        """通过 pydirectinput 在前台发送按键。"""
        pydirectinput = self._load_pydirectinput()
        pydirectinput.press(self._normalize_key(key), presses=max(int(presses), 1), interval=max(interval_s, 0.0))

    def _foreground_key_down(self, key: str) -> None:
        """通过 pydirectinput 在前台按下按键。"""
        pydirectinput = self._load_pydirectinput()
        pydirectinput.keyDown(self._normalize_key(key))

    def _foreground_key_up(self, key: str) -> None:
        """通过 pydirectinput 在前台释放按键。"""
        pydirectinput = self._load_pydirectinput()
        pydirectinput.keyUp(self._normalize_key(key))

    def send_text(
        self,
        *,
        text: str,
        hwnd: int | str | None = None,
        mode: InputMode = "auto",
        interval_s: float = 0.02,
        allow_foreground_fallback: bool = False,
    ) -> InputActionResult:
        """发送文本内容。

        Args:
            text: 待输入文本。
            hwnd: 可选目标窗口句柄。提供后优先尝试后台输入。
            mode: 输入模式。支持 ``auto``、``background``、``foreground``。
            interval_s: 字符间隔秒数。
            allow_foreground_fallback: ``auto`` 模式下后台失败时是否允许回退到前台输入。

        Returns:
            输入执行结果对象。
        """
        normalized_mode = self._normalize_mode(mode)
        normalized_hwnd = self._normalize_hwnd(hwnd)
        text = str(text)
        if not text:
            return InputActionResult(success=True, action="send_text", mode=normalized_mode, hwnd=normalized_hwnd, detail="")

        if normalized_mode in {"auto", "background"} and normalized_hwnd is not None:
            try:
                self._background_send_text(normalized_hwnd, text, interval_s)
                return InputActionResult(
                    success=True,
                    action="send_text",
                    mode="background",
                    hwnd=normalized_hwnd,
                    detail=text,
                )
            except Exception as exc:
                if normalized_mode == "background" or not allow_foreground_fallback:
                    return InputActionResult(
                        success=False,
                        action="send_text",
                        mode="background",
                        hwnd=normalized_hwnd,
                        detail=text,
                        reason=str(exc),
                    )

        if normalized_mode == "foreground" or normalized_mode == "auto":
            try:
                self._foreground_write(text, interval_s)
                return InputActionResult(
                    success=True,
                    action="send_text",
                    mode="foreground",
                    hwnd=normalized_hwnd,
                    detail=text,
                )
            except Exception as exc:
                return InputActionResult(
                    success=False,
                    action="send_text",
                    mode="foreground",
                    hwnd=normalized_hwnd,
                    detail=text,
                    reason=str(exc),
                )

        return InputActionResult(
            success=False,
            action="send_text",
            mode=normalized_mode,
            hwnd=normalized_hwnd,
            detail=text,
            reason="未找到可执行的输入模式",
        )

    def input_text(self, **kwargs) -> InputActionResult:
        """`send_text` 的别名，便于兼容不同命名习惯。"""
        return self.send_text(**kwargs)

    def key_down(
        self,
        *,
        key: str,
        hwnd: int | str | None = None,
        mode: InputMode = "auto",
        allow_foreground_fallback: bool = False,
    ) -> InputActionResult:
        """按下指定按键，不立即抬起。"""
        normalized_mode = self._normalize_mode(mode)
        normalized_hwnd = self._normalize_hwnd(hwnd)

        if normalized_mode in {"auto", "background"} and normalized_hwnd is not None:
            try:
                self._background_key_event(normalized_hwnd, key, is_key_up=False)
                return InputActionResult(True, "key_down", "background", normalized_hwnd, self._normalize_key(key))
            except Exception as exc:
                if normalized_mode == "background" or not allow_foreground_fallback:
                    return InputActionResult(False, "key_down", "background", normalized_hwnd, self._normalize_key(key), str(exc))

        if normalized_mode in {"auto", "foreground"}:
            try:
                self._foreground_key_down(key)
                return InputActionResult(True, "key_down", "foreground", normalized_hwnd, self._normalize_key(key))
            except Exception as exc:
                return InputActionResult(False, "key_down", "foreground", normalized_hwnd, self._normalize_key(key), str(exc))

        return InputActionResult(False, "key_down", normalized_mode, normalized_hwnd, self._normalize_key(key), "未找到可执行的输入模式")

    def key_up(
        self,
        *,
        key: str,
        hwnd: int | str | None = None,
        mode: InputMode = "auto",
        allow_foreground_fallback: bool = False,
    ) -> InputActionResult:
        """释放指定按键。"""
        normalized_mode = self._normalize_mode(mode)
        normalized_hwnd = self._normalize_hwnd(hwnd)

        if normalized_mode in {"auto", "background"} and normalized_hwnd is not None:
            try:
                self._background_key_event(normalized_hwnd, key, is_key_up=True)
                return InputActionResult(True, "key_up", "background", normalized_hwnd, self._normalize_key(key))
            except Exception as exc:
                if normalized_mode == "background" or not allow_foreground_fallback:
                    return InputActionResult(False, "key_up", "background", normalized_hwnd, self._normalize_key(key), str(exc))

        if normalized_mode in {"auto", "foreground"}:
            try:
                self._foreground_key_up(key)
                return InputActionResult(True, "key_up", "foreground", normalized_hwnd, self._normalize_key(key))
            except Exception as exc:
                return InputActionResult(False, "key_up", "foreground", normalized_hwnd, self._normalize_key(key), str(exc))

        return InputActionResult(False, "key_up", normalized_mode, normalized_hwnd, self._normalize_key(key), "未找到可执行的输入模式")

    def press_key(
        self,
        *,
        key: str,
        hwnd: int | str | None = None,
        mode: InputMode = "auto",
        presses: int = 1,
        interval_s: float = 0.05,
        allow_foreground_fallback: bool = False,
    ) -> InputActionResult:
        """发送单个按键，可重复多次。"""
        normalized_mode = self._normalize_mode(mode)
        normalized_hwnd = self._normalize_hwnd(hwnd)
        presses = max(int(presses), 1)

        if normalized_mode in {"auto", "background"} and normalized_hwnd is not None:
            try:
                for _ in range(presses):
                    self._background_key_event(normalized_hwnd, key, is_key_up=False)
                    self._background_key_event(normalized_hwnd, key, is_key_up=True)
                    if interval_s > 0:
                        time.sleep(interval_s)
                return InputActionResult(True, "press_key", "background", normalized_hwnd, self._normalize_key(key))
            except Exception as exc:
                if normalized_mode == "background" or not allow_foreground_fallback:
                    return InputActionResult(False, "press_key", "background", normalized_hwnd, self._normalize_key(key), str(exc))

        if normalized_mode in {"auto", "foreground"}:
            try:
                self._foreground_press(key, presses, interval_s)
                return InputActionResult(True, "press_key", "foreground", normalized_hwnd, self._normalize_key(key))
            except Exception as exc:
                return InputActionResult(False, "press_key", "foreground", normalized_hwnd, self._normalize_key(key), str(exc))

        return InputActionResult(False, "press_key", normalized_mode, normalized_hwnd, self._normalize_key(key), "未找到可执行的输入模式")

    def hotkey(
        self,
        *,
        keys: list[str] | tuple[str, ...],
        hwnd: int | str | None = None,
        mode: InputMode = "auto",
        interval_s: float = 0.05,
        allow_foreground_fallback: bool = False,
    ) -> InputActionResult:
        """发送组合键，例如 `ctrl+a`。"""
        normalized_mode = self._normalize_mode(mode)
        normalized_hwnd = self._normalize_hwnd(hwnd)
        key_list = [self._normalize_key(item) for item in keys if str(item).strip()]
        if not key_list:
            return InputActionResult(False, "hotkey", normalized_mode, normalized_hwnd, reason="组合键不能为空")

        if normalized_mode in {"auto", "background"} and normalized_hwnd is not None:
            try:
                for key in key_list[:-1]:
                    self._background_key_event(normalized_hwnd, key, is_key_up=False)
                    if interval_s > 0:
                        time.sleep(interval_s)
                self._background_key_event(normalized_hwnd, key_list[-1], is_key_up=False)
                self._background_key_event(normalized_hwnd, key_list[-1], is_key_up=True)
                for key in reversed(key_list[:-1]):
                    self._background_key_event(normalized_hwnd, key, is_key_up=True)
                    if interval_s > 0:
                        time.sleep(interval_s)
                return InputActionResult(True, "hotkey", "background", normalized_hwnd, "+".join(key_list))
            except Exception as exc:
                if normalized_mode == "background" or not allow_foreground_fallback:
                    return InputActionResult(False, "hotkey", "background", normalized_hwnd, "+".join(key_list), str(exc))

        if normalized_mode in {"auto", "foreground"}:
            try:
                pydirectinput = self._load_pydirectinput()
                pydirectinput.hotkey(*key_list, interval=max(interval_s, 0.0))
                return InputActionResult(True, "hotkey", "foreground", normalized_hwnd, "+".join(key_list))
            except Exception as exc:
                return InputActionResult(False, "hotkey", "foreground", normalized_hwnd, "+".join(key_list), str(exc))

        return InputActionResult(False, "hotkey", normalized_mode, normalized_hwnd, "+".join(key_list), "未找到可执行的输入模式")


_DEFAULT_INPUT_TOOL = InputTool()


def send_text(**kwargs) -> InputActionResult:
    """使用默认输入工具发送文本。"""
    return _DEFAULT_INPUT_TOOL.send_text(**kwargs)


def input_text(**kwargs) -> InputActionResult:
    """使用默认输入工具输入文本。"""
    return _DEFAULT_INPUT_TOOL.input_text(**kwargs)


def key_down(**kwargs) -> InputActionResult:
    """使用默认输入工具按下按键。"""
    return _DEFAULT_INPUT_TOOL.key_down(**kwargs)


def key_up(**kwargs) -> InputActionResult:
    """使用默认输入工具释放按键。"""
    return _DEFAULT_INPUT_TOOL.key_up(**kwargs)


def press_key(**kwargs) -> InputActionResult:
    """使用默认输入工具发送按键。"""
    return _DEFAULT_INPUT_TOOL.press_key(**kwargs)


def hotkey(**kwargs) -> InputActionResult:
    """使用默认输入工具发送组合键。"""
    return _DEFAULT_INPUT_TOOL.hotkey(**kwargs)
