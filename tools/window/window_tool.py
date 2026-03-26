from __future__ import annotations

"""Win32 窗口操作工具，提供窗口查找、枚举与常见状态控制能力。"""

import time
from dataclasses import dataclass


@dataclass(slots=True)
class WindowRect:
    """窗口矩形信息。"""

    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        """返回矩形宽度。"""
        return max(0, self.right - self.left)

    @property
    def height(self) -> int:
        """返回矩形高度。"""
        return max(0, self.bottom - self.top)


@dataclass(slots=True)
class WindowInfo:
    """窗口基础信息。"""

    hwnd: int
    title: str
    class_name: str
    process_id: int
    thread_id: int
    visible: bool
    enabled: bool
    rect: WindowRect
    parent_hwnd: int
    control_id: int


class WindowTool:
    """原生 Win32 窗口工具类。"""

    def __init__(self) -> None:
        """初始化延迟加载句柄。"""
        self._win32con = None
        self._win32api = None
        self._win32gui = None
        self._win32process = None

    def _load_win32(self):
        """按需加载 pywin32 模块。

        Returns:
            ``(win32gui, win32con, win32api, win32process)`` 模块元组。
        """
        if self._win32gui is None:
            import win32api
            import win32con
            import win32gui
            import win32process

            self._win32gui = win32gui
            self._win32con = win32con
            self._win32api = win32api
            self._win32process = win32process
        return self._win32gui, self._win32con, self._win32api, self._win32process

    def normalize_hwnd(self, hwnd: int | str) -> int:
        """标准化窗口句柄。

        Args:
            hwnd: 十进制或十六进制字符串，也支持整数。

        Returns:
            标准化后的整数句柄。
        """
        if isinstance(hwnd, int):
            return hwnd
        raw = str(hwnd).strip().lower()
        if raw.startswith("0x"):
            return int(raw, 16)
        return int(raw)

    def _is_valid_window(self, hwnd: int) -> bool:
        """判断句柄是否为有效窗口。

        Args:
            hwnd: 目标窗口句柄。

        Returns:
            有效时返回 ``True`` 。
        """
        win32gui, _, _, _ = self._load_win32()
        return bool(hwnd) and bool(win32gui.IsWindow(hwnd))

    def _safe_get_window_text(self, hwnd: int) -> str:
        """安全获取窗口标题。"""
        win32gui, _, _, _ = self._load_win32()
        try:
            return str(win32gui.GetWindowText(hwnd) or "")
        except Exception:
            return ""

    def _safe_get_class_name(self, hwnd: int) -> str:
        """安全获取窗口类名。"""
        win32gui, _, _, _ = self._load_win32()
        try:
            return str(win32gui.GetClassName(hwnd) or "")
        except Exception:
            return ""

    def _safe_get_control_id(self, hwnd: int) -> int:
        """安全获取控件 ID。"""
        win32gui, _, _, _ = self._load_win32()
        try:
            return int(win32gui.GetDlgCtrlID(hwnd))
        except Exception:
            return 0

    def _match_value(self, actual: str, expected: str | None, fuzzy: bool) -> bool:
        """判断字符串条件是否命中。"""
        if expected is None:
            return True
        actual_text = str(actual or "")
        expected_text = str(expected or "")
        if fuzzy:
            return expected_text.lower() in actual_text.lower()
        return actual_text.lower() == expected_text.lower()

    def get_window_rect(self, hwnd: int | str, client_only: bool = False) -> WindowRect:
        """获取窗口矩形位置与大小。

        Args:
            hwnd: 目标窗口句柄。
            client_only: 是否返回客户区矩形。

        Returns:
            结构化矩形对象。
        """
        hwnd_value = self.normalize_hwnd(hwnd)
        win32gui, _, _, _ = self._load_win32()
        if client_only:
            left, top, right, bottom = win32gui.GetClientRect(hwnd_value)
            screen_left, screen_top = win32gui.ClientToScreen(hwnd_value, (left, top))
            screen_right, screen_bottom = win32gui.ClientToScreen(hwnd_value, (right, bottom))
            return WindowRect(screen_left, screen_top, screen_right, screen_bottom)
        left, top, right, bottom = win32gui.GetWindowRect(hwnd_value)
        return WindowRect(left, top, right, bottom)

    def _build_window_info(self, hwnd: int) -> WindowInfo:
        """构建窗口信息对象。"""
        win32gui, _, _, win32process = self._load_win32()
        thread_id, process_id = win32process.GetWindowThreadProcessId(hwnd)
        parent_hwnd = int(win32gui.GetParent(hwnd) or 0)
        return WindowInfo(
            hwnd=hwnd,
            title=self._safe_get_window_text(hwnd),
            class_name=self._safe_get_class_name(hwnd),
            process_id=int(process_id),
            thread_id=int(thread_id),
            visible=bool(win32gui.IsWindowVisible(hwnd)),
            enabled=bool(win32gui.IsWindowEnabled(hwnd)),
            rect=self.get_window_rect(hwnd),
            parent_hwnd=parent_hwnd,
            control_id=self._safe_get_control_id(hwnd),
        )

    def enum_windows(self, include_children: bool = False, root_hwnd: int | str | None = None) -> list[WindowInfo]:
        """枚举窗口。

        Args:
            include_children: 是否递归包含子窗口。
            root_hwnd: 指定起始窗口；留空时枚举所有顶层窗口。

        Returns:
            窗口信息列表。
        """
        win32gui, _, _, _ = self._load_win32()
        result: list[WindowInfo] = []

        def append_window(hwnd: int) -> None:
            if self._is_valid_window(hwnd):
                result.append(self._build_window_info(hwnd))

        if root_hwnd is None:
            win32gui.EnumWindows(lambda hwnd, _: append_window(hwnd), None)
        else:
            root_value = self.normalize_hwnd(root_hwnd)
            append_window(root_value)

        if include_children:
            targets = [item.hwnd for item in list(result)]
            seen = {item.hwnd for item in result}
            while targets:
                parent = targets.pop(0)
                child_hwnds: list[int] = []
                win32gui.EnumChildWindows(parent, lambda hwnd, _: child_hwnds.append(hwnd), None)
                for child_hwnd in child_hwnds:
                    if child_hwnd in seen or not self._is_valid_window(child_hwnd):
                        continue
                    seen.add(child_hwnd)
                    targets.append(child_hwnd)
                    result.append(self._build_window_info(child_hwnd))
        return result

    def enum_windows_by_pid(self, pid: int, include_children: bool = True) -> list[WindowInfo]:
        """枚举指定进程的窗口。"""
        return [item for item in self.enum_windows(include_children=include_children) if item.process_id == int(pid)]

    def find_windows(
        self,
        *,
        class_name: str | None = None,
        title: str | None = None,
        fuzzy: bool = True,
        include_children: bool = True,
        pid: int | None = None,
        visible_only: bool = False,
        root_hwnd: int | str | None = None,
    ) -> list[WindowInfo]:
        """按类名和标题查找窗口。

        Args:
            class_name: 目标类名。
            title: 目标标题。
            fuzzy: 是否模糊匹配。
            include_children: 是否递归子窗口。
            pid: 限制进程 ID。
            visible_only: 是否仅返回可见窗口。
            root_hwnd: 限制搜索起点窗口。

        Returns:
            命中的窗口信息列表。
        """
        candidates = self.enum_windows(include_children=include_children, root_hwnd=root_hwnd)
        results: list[WindowInfo] = []
        for item in candidates:
            if pid is not None and item.process_id != int(pid):
                continue
            if visible_only and not item.visible:
                continue
            if not self._match_value(item.class_name, class_name, fuzzy):
                continue
            if not self._match_value(item.title, title, fuzzy):
                continue
            results.append(item)
        return results

    def find_hwnd(
        self,
        *,
        class_name: str | None = None,
        title: str | None = None,
        fuzzy: bool = True,
        include_children: bool = True,
        pid: int | None = None,
        visible_only: bool = False,
        root_hwnd: int | str | None = None,
    ) -> int | None:
        """按条件查找首个窗口句柄。"""
        matches = self.find_windows(
            class_name=class_name,
            title=title,
            fuzzy=fuzzy,
            include_children=include_children,
            pid=pid,
            visible_only=visible_only,
            root_hwnd=root_hwnd,
        )
        return matches[0].hwnd if matches else None

    def get_window_value(self, hwnd: int | str) -> str:
        """获取窗口 value，当前等价于窗口标题文本。"""
        return self._safe_get_window_text(self.normalize_hwnd(hwnd))

    def set_window_value(self, hwnd: int | str, value: str) -> bool:
        """设置窗口 value，当前等价于设置窗口标题文本。"""
        win32gui, _, _, _ = self._load_win32()
        hwnd_value = self.normalize_hwnd(hwnd)
        try:
            win32gui.SetWindowText(hwnd_value, str(value))
            return True
        except Exception:
            return False

    def is_window_visible(self, hwnd: int | str) -> bool:
        """判断窗口是否可见。"""
        win32gui, _, _, _ = self._load_win32()
        return bool(win32gui.IsWindowVisible(self.normalize_hwnd(hwnd)))

    def show_window(self, hwnd: int | str, cmd_show: int) -> bool:
        """按指定 show 命令显示窗口。"""
        win32gui, _, _, _ = self._load_win32()
        hwnd_value = self.normalize_hwnd(hwnd)
        try:
            win32gui.ShowWindow(hwnd_value, int(cmd_show))
            return True
        except Exception:
            return False

    def maximize_window(self, hwnd: int | str) -> bool:
        """最大化窗口。"""
        _, win32con, _, _ = self._load_win32()
        return self.show_window(hwnd, win32con.SW_MAXIMIZE)

    def minimize_window(self, hwnd: int | str) -> bool:
        """最小化窗口。"""
        _, win32con, _, _ = self._load_win32()
        return self.show_window(hwnd, win32con.SW_MINIMIZE)

    def restore_window(self, hwnd: int | str) -> bool:
        """恢复窗口。"""
        _, win32con, _, _ = self._load_win32()
        return self.show_window(hwnd, win32con.SW_RESTORE)

    def get_window_style(self, hwnd: int | str, ex_style: bool = False) -> int:
        """获取窗口样式值。"""
        win32gui, win32con, _, _ = self._load_win32()
        index = win32con.GWL_EXSTYLE if ex_style else win32con.GWL_STYLE
        return int(win32gui.GetWindowLong(self.normalize_hwnd(hwnd), index))

    def set_window_style(self, hwnd: int | str, style: int, ex_style: bool = False, redraw: bool = True) -> bool:
        """设置窗口样式值。"""
        win32gui, win32con, _, _ = self._load_win32()
        hwnd_value = self.normalize_hwnd(hwnd)
        index = win32con.GWL_EXSTYLE if ex_style else win32con.GWL_STYLE
        try:
            win32gui.SetWindowLong(hwnd_value, index, int(style))
            if redraw:
                win32gui.SetWindowPos(
                    hwnd_value,
                    0,
                    0,
                    0,
                    0,
                    0,
                    win32con.SWP_NOMOVE
                    | win32con.SWP_NOSIZE
                    | win32con.SWP_NOZORDER
                    | win32con.SWP_NOACTIVATE
                    | win32con.SWP_FRAMECHANGED,
                )
            return True
        except Exception:
            return False

    def add_window_style(self, hwnd: int | str, style_flag: int, ex_style: bool = False) -> bool:
        """为窗口样式添加位标记。"""
        current_style = self.get_window_style(hwnd, ex_style=ex_style)
        return self.set_window_style(hwnd, current_style | int(style_flag), ex_style=ex_style)

    def remove_window_style(self, hwnd: int | str, style_flag: int, ex_style: bool = False) -> bool:
        """移除窗口样式位标记。"""
        current_style = self.get_window_style(hwnd, ex_style=ex_style)
        return self.set_window_style(hwnd, current_style & ~int(style_flag), ex_style=ex_style)

    def find_window_by_control_id(
        self,
        parent_hwnd: int | str,
        control_id: int,
        include_children: bool = True,
    ) -> WindowInfo | None:
        """按控件 ID 从父窗口下查找窗口。"""
        parent_value = self.normalize_hwnd(parent_hwnd)
        for item in self.enum_windows(include_children=include_children, root_hwnd=parent_value):
            if item.hwnd == parent_value:
                continue
            if item.control_id == int(control_id):
                return item
        return None

    def set_topmost(self, hwnd: int | str) -> bool:
        """将窗口置顶。"""
        win32gui, win32con, _, _ = self._load_win32()
        try:
            win32gui.SetWindowPos(
                self.normalize_hwnd(hwnd),
                win32con.HWND_TOPMOST,
                0,
                0,
                0,
                0,
                win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE,
            )
            return True
        except Exception:
            return False

    def unset_topmost(self, hwnd: int | str) -> bool:
        """取消窗口置顶。"""
        win32gui, win32con, _, _ = self._load_win32()
        try:
            win32gui.SetWindowPos(
                self.normalize_hwnd(hwnd),
                win32con.HWND_NOTOPMOST,
                0,
                0,
                0,
                0,
                win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE,
            )
            return True
        except Exception:
            return False

    def mark_window_position(
        self,
        hwnd: int | str,
        *,
        blink_count: int = 3,
        blink_interval_ms: int = 180,
        color: int = 0x0000FF,
        thickness: int = 3,
    ) -> bool:
        """根据窗口矩形绘制闪烁边框，便于人工定位窗口位置。

        Args:
            hwnd: 目标窗口句柄。
            blink_count: 闪烁次数。
            blink_interval_ms: 每次闪烁间隔，单位毫秒。
            color: 画笔颜色，按 Win32 BGR 整数传入。
            thickness: 边框粗细。

        Returns:
            绘制流程是否正常执行完成。
        """
        win32gui, win32con, _, _ = self._load_win32()
        hwnd_value = self.normalize_hwnd(hwnd)
        rect = self.get_window_rect(hwnd_value)
        desktop_dc = win32gui.GetWindowDC(0)
        if not desktop_dc:
            return False
        pen = win32gui.CreatePen(win32con.PS_SOLID, max(1, int(thickness)), int(color))
        brush = win32gui.GetStockObject(win32con.NULL_BRUSH)
        old_pen = win32gui.SelectObject(desktop_dc, pen)
        old_brush = win32gui.SelectObject(desktop_dc, brush)
        try:
            for _ in range(max(1, int(blink_count))):
                win32gui.Rectangle(desktop_dc, rect.left, rect.top, rect.right, rect.bottom)
                time.sleep(max(int(blink_interval_ms), 10) / 1000.0)
                win32gui.Rectangle(desktop_dc, rect.left, rect.top, rect.right, rect.bottom)
                time.sleep(max(int(blink_interval_ms), 10) / 1000.0)
        finally:
            win32gui.SelectObject(desktop_dc, old_pen)
            win32gui.SelectObject(desktop_dc, old_brush)
            win32gui.DeleteObject(pen)
            win32gui.ReleaseDC(0, desktop_dc)
            try:
                win32gui.RedrawWindow(hwnd_value, None, None, win32con.RDW_INVALIDATE | win32con.RDW_FRAME | win32con.RDW_UPDATENOW)
            except Exception:
                pass
        return True


_DEFAULT_WINDOW_TOOL = WindowTool()


def enum_windows(include_children: bool = False, root_hwnd: int | str | None = None) -> list[WindowInfo]:
    """枚举窗口的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.enum_windows(include_children=include_children, root_hwnd=root_hwnd)


def find_windows(**kwargs) -> list[WindowInfo]:
    """查找窗口的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.find_windows(**kwargs)


def find_hwnd(**kwargs) -> int | None:
    """查找句柄的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.find_hwnd(**kwargs)


def maximize_window(hwnd: int | str) -> bool:
    """最大化窗口的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.maximize_window(hwnd)


def minimize_window(hwnd: int | str) -> bool:
    """最小化窗口的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.minimize_window(hwnd)


def restore_window(hwnd: int | str) -> bool:
    """恢复窗口的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.restore_window(hwnd)


def is_window_visible(hwnd: int | str) -> bool:
    """判断窗口可见性的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.is_window_visible(hwnd)


def get_window_rect(hwnd: int | str, client_only: bool = False) -> WindowRect:
    """获取窗口矩形的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.get_window_rect(hwnd, client_only=client_only)


def get_window_value(hwnd: int | str) -> str:
    """获取窗口标题文本的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.get_window_value(hwnd)


def set_window_value(hwnd: int | str, value: str) -> bool:
    """设置窗口标题文本的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.set_window_value(hwnd, value)


def get_window_style(hwnd: int | str, ex_style: bool = False) -> int:
    """获取窗口样式的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.get_window_style(hwnd, ex_style=ex_style)


def set_window_style(hwnd: int | str, style: int, ex_style: bool = False, redraw: bool = True) -> bool:
    """设置窗口样式的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.set_window_style(hwnd, style=style, ex_style=ex_style, redraw=redraw)


def find_window_by_control_id(parent_hwnd: int | str, control_id: int, include_children: bool = True) -> WindowInfo | None:
    """按控件 ID 查找窗口的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.find_window_by_control_id(parent_hwnd, control_id=control_id, include_children=include_children)


def enum_windows_by_pid(pid: int, include_children: bool = True) -> list[WindowInfo]:
    """枚举指定进程窗口的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.enum_windows_by_pid(pid, include_children=include_children)


def mark_window_position(hwnd: int | str, **kwargs) -> bool:
    """标记窗口位置的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.mark_window_position(hwnd, **kwargs)


def set_topmost(hwnd: int | str) -> bool:
    """窗口置顶的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.set_topmost(hwnd)


def unset_topmost(hwnd: int | str) -> bool:
    """取消窗口置顶的便捷函数。"""
    return _DEFAULT_WINDOW_TOOL.unset_topmost(hwnd)
