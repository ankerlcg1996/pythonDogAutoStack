from __future__ import annotations

"""UIAutomation 便捷封装，补充查找、取值与窗口代理操作能力。"""

from dataclasses import dataclass

from tools.window import WindowRect, WindowTool


@dataclass(slots=True)
class UIAControlInfo:
    """UIA 控件信息。"""

    name: str
    class_name: str
    automation_id: str
    control_type: str
    hwnd: int
    process_id: int
    visible: bool
    rect: WindowRect | None
    control: object


class UIAutomationTool:
    """基于 ``uiautomation`` 的 UIA 便捷工具类。"""

    def __init__(self) -> None:
        """初始化延迟加载句柄。"""
        self._uia = None
        self._window_tool = WindowTool()

    def _load_uia(self):
        """按需加载 ``uiautomation`` 模块。

        Returns:
            已加载的 ``uiautomation`` 模块对象。
        """
        if self._uia is None:
            import uiautomation

            self._uia = uiautomation
        return self._uia

    def get_root_control(self):
        """获取桌面根控件。"""
        uia = self._load_uia()
        return uia.GetRootControl()

    def control_from_handle(self, hwnd: int | str):
        """根据窗口句柄获取 UIA 控件对象。"""
        uia = self._load_uia()
        return uia.ControlFromHandle(self._window_tool.normalize_hwnd(hwnd))

    def _safe_attr(self, control, attr_name: str, default=None):
        """安全读取控件属性。"""
        try:
            return getattr(control, attr_name)
        except Exception:
            return default

    def _safe_bounding_rect(self, control) -> WindowRect | None:
        """安全读取控件矩形。"""
        rect = self._safe_attr(control, "BoundingRectangle")
        if rect is None:
            return None
        left = int(getattr(rect, "left", getattr(rect, "Left", 0)))
        top = int(getattr(rect, "top", getattr(rect, "Top", 0)))
        right = int(getattr(rect, "right", getattr(rect, "Right", left)))
        bottom = int(getattr(rect, "bottom", getattr(rect, "Bottom", top)))
        return WindowRect(left, top, right, bottom)

    def _iter_controls(self, root=None, include_root: bool = True, max_depth: int = 8):
        """递归遍历控件树。

        Args:
            root: 起始控件；留空时从桌面根控件开始。
            include_root: 是否包含起始控件本身。
            max_depth: 最大递归深度。

        Yields:
            遍历到的 UIA 控件对象。
        """
        root_control = root or self.get_root_control()

        def walk(control, depth: int):
            if include_root or depth > 0:
                yield control
            if depth >= max_depth:
                return
            get_children = getattr(control, "GetChildren", None)
            if not callable(get_children):
                return
            for child in get_children() or []:
                yield from walk(child, depth + 1)

        yield from walk(root_control, 0)

    def get_control_info(self, control) -> UIAControlInfo:
        """将原始 UIA 控件对象转换为统一信息结构。"""
        hwnd = int(self._safe_attr(control, "NativeWindowHandle", 0) or 0)
        process_id = int(self._safe_attr(control, "ProcessId", 0) or 0)
        is_offscreen = bool(self._safe_attr(control, "IsOffscreen", False))
        control_type_id = self._safe_attr(control, "ControlType")
        uia = self._load_uia()
        control_type_names = getattr(uia, "ControlTypeNames", {})
        control_type = str(control_type_names.get(control_type_id, control_type_id or ""))
        return UIAControlInfo(
            name=str(self._safe_attr(control, "Name", "") or ""),
            class_name=str(self._safe_attr(control, "ClassName", "") or ""),
            automation_id=str(self._safe_attr(control, "AutomationId", "") or ""),
            control_type=control_type,
            hwnd=hwnd,
            process_id=process_id,
            visible=not is_offscreen,
            rect=self._safe_bounding_rect(control),
            control=control,
        )

    def find_controls(
        self,
        *,
        name: str | None = None,
        class_name: str | None = None,
        automation_id: str | None = None,
        control_type: str | None = None,
        pid: int | None = None,
        fuzzy: bool = True,
        visible_only: bool = False,
        root=None,
        include_root: bool = True,
        max_depth: int = 8,
    ) -> list[UIAControlInfo]:
        """按名称、类名等条件查找控件。"""
        results: list[UIAControlInfo] = []
        for control in self._iter_controls(root=root, include_root=include_root, max_depth=max_depth):
            info = self.get_control_info(control)
            if pid is not None and info.process_id != int(pid):
                continue
            if visible_only and not info.visible:
                continue
            if not self._window_tool._match_value(info.name, name, fuzzy):
                continue
            if not self._window_tool._match_value(info.class_name, class_name, fuzzy):
                continue
            if not self._window_tool._match_value(info.automation_id, automation_id, fuzzy):
                continue
            if not self._window_tool._match_value(info.control_type, control_type, fuzzy):
                continue
            results.append(info)
        return results

    def find_control(self, **kwargs) -> UIAControlInfo | None:
        """按条件查找首个控件。"""
        matches = self.find_controls(**kwargs)
        return matches[0] if matches else None

    def find_hwnds(self, **kwargs) -> list[int]:
        """按 UIA 条件查找对应的窗口句柄列表。"""
        hwnds: list[int] = []
        seen: set[int] = set()
        for item in self.find_controls(**kwargs):
            if item.hwnd and item.hwnd not in seen:
                seen.add(item.hwnd)
                hwnds.append(item.hwnd)
        return hwnds

    def find_hwnd(self, **kwargs) -> int | None:
        """按 UIA 条件查找首个窗口句柄。"""
        hwnds = self.find_hwnds(**kwargs)
        return hwnds[0] if hwnds else None

    def _resolve_hwnd(self, target) -> int | None:
        """从 UIA 控件或句柄中解析出窗口句柄。"""
        if target is None:
            return None
        if isinstance(target, (int, str)):
            return self._window_tool.normalize_hwnd(target)
        hwnd = self._safe_attr(target, "NativeWindowHandle", 0)
        return int(hwnd or 0) or None

    def is_control_visible(self, control) -> bool:
        """判断控件是否可见。"""
        return not bool(self._safe_attr(control, "IsOffscreen", False))

    def get_control_rect(self, control) -> WindowRect | None:
        """获取控件矩形。"""
        return self._safe_bounding_rect(control)

    def get_value(self, target) -> str:
        """获取控件或窗口的 value。

        优先使用 UIA ValuePattern，失败时回退到窗口标题文本。
        """
        if not isinstance(target, (int, str)):
            pattern_getter = getattr(target, "GetValuePattern", None)
            if callable(pattern_getter):
                try:
                    pattern = pattern_getter()
                    for attr_name in ("Value", "CurrentValue"):
                        value = getattr(pattern, attr_name, None)
                        if value not in (None, ""):
                            return str(value)
                except Exception:
                    pass
            name = self._safe_attr(target, "Name", None)
            if name:
                return str(name)
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.get_window_value(hwnd) if hwnd else ""

    def set_value(self, target, value: str) -> bool:
        """设置控件或窗口的 value。

        优先使用 UIA ValuePattern，失败时回退到窗口标题文本。
        """
        if not isinstance(target, (int, str)):
            pattern_getter = getattr(target, "GetValuePattern", None)
            if callable(pattern_getter):
                try:
                    pattern = pattern_getter()
                    set_value = getattr(pattern, "SetValue", None)
                    if callable(set_value):
                        set_value(str(value))
                        return True
                except Exception:
                    pass
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.set_window_value(hwnd, value) if hwnd else False

    def maximize_window(self, target) -> bool:
        """最大化控件所属窗口。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.maximize_window(hwnd) if hwnd else False

    def minimize_window(self, target) -> bool:
        """最小化控件所属窗口。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.minimize_window(hwnd) if hwnd else False

    def restore_window(self, target) -> bool:
        """恢复控件所属窗口。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.restore_window(hwnd) if hwnd else False

    def show_window(self, target, cmd_show: int) -> bool:
        """按指定 show 命令显示控件所属窗口。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.show_window(hwnd, cmd_show) if hwnd else False

    def is_window_visible(self, target) -> bool:
        """判断控件所属窗口是否可见。"""
        hwnd = self._resolve_hwnd(target)
        if hwnd:
            return self._window_tool.is_window_visible(hwnd)
        if not isinstance(target, (int, str)):
            return self.is_control_visible(target)
        return False

    def get_window_rect(self, target, client_only: bool = False) -> WindowRect | None:
        """获取控件所属窗口矩形。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.get_window_rect(hwnd, client_only=client_only) if hwnd else self.get_control_rect(target)

    def get_window_value(self, target) -> str:
        """获取控件所属窗口 value。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.get_window_value(hwnd) if hwnd else self.get_value(target)

    def set_window_value(self, target, value: str) -> bool:
        """设置控件所属窗口 value。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.set_window_value(hwnd, value) if hwnd else False

    def get_window_style(self, target, ex_style: bool = False) -> int | None:
        """获取控件所属窗口样式。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.get_window_style(hwnd, ex_style=ex_style) if hwnd else None

    def set_window_style(self, target, style: int, ex_style: bool = False, redraw: bool = True) -> bool:
        """设置控件所属窗口样式。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.set_window_style(hwnd, style=style, ex_style=ex_style, redraw=redraw) if hwnd else False

    def mark_window_position(self, target, **kwargs) -> bool:
        """标记控件所属窗口位置。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.mark_window_position(hwnd, **kwargs) if hwnd else False

    def set_topmost(self, target) -> bool:
        """置顶控件所属窗口。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.set_topmost(hwnd) if hwnd else False

    def unset_topmost(self, target) -> bool:
        """取消控件所属窗口置顶。"""
        hwnd = self._resolve_hwnd(target)
        return self._window_tool.unset_topmost(hwnd) if hwnd else False
