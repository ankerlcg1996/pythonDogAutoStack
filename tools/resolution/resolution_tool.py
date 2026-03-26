from __future__ import annotations

import ctypes
from dataclasses import dataclass


@dataclass(slots=True)
class ResolutionInfo:
    screen_width: int
    screen_height: int
    dpi_x: int
    dpi_y: int
    scale_x: float
    scale_y: float


class ResolutionTool:
    """分辨率、DPI 与坐标映射工具。"""

    def _load_user32(self):
        return ctypes.windll.user32

    def get_system_resolution(self) -> tuple[int, int]:
        user32 = self._load_user32()
        return int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))

    def get_system_dpi(self) -> tuple[int, int]:
        try:
            user32 = self._load_user32()
            dpi = int(user32.GetDpiForSystem())
            return dpi, dpi
        except Exception:
            return 96, 96

    def get_window_dpi(self, hwnd: int | str) -> tuple[int, int]:
        try:
            from tools.window import WindowTool

            normalized_hwnd = WindowTool().normalize_hwnd(hwnd)
            user32 = self._load_user32()
            dpi = int(user32.GetDpiForWindow(normalized_hwnd))
            return dpi, dpi
        except Exception:
            return self.get_system_dpi()

    def get_resolution_info(self, hwnd: int | str | None = None) -> ResolutionInfo:
        width, height = self.get_system_resolution()
        dpi_x, dpi_y = self.get_window_dpi(hwnd) if hwnd is not None else self.get_system_dpi()
        return ResolutionInfo(width, height, dpi_x, dpi_y, dpi_x / 96.0, dpi_y / 96.0)

    def scale_point(self, point: tuple[int, int], scale_x: float, scale_y: float | None = None) -> tuple[int, int]:
        real_scale_y = scale_y if scale_y is not None else scale_x
        return int(round(point[0] * scale_x)), int(round(point[1] * real_scale_y))

    def unscale_point(self, point: tuple[int, int], scale_x: float, scale_y: float | None = None) -> tuple[int, int]:
        real_scale_y = scale_y if scale_y is not None else scale_x
        if scale_x == 0 or real_scale_y == 0:
            raise ValueError("scale must not be zero")
        return int(round(point[0] / scale_x)), int(round(point[1] / real_scale_y))

    def scale_rect(self, rect: tuple[int, int, int, int], scale_x: float, scale_y: float | None = None) -> tuple[int, int, int, int]:
        left_top = self.scale_point((rect[0], rect[1]), scale_x, scale_y)
        right_bottom = self.scale_point((rect[2], rect[3]), scale_x, scale_y)
        return left_top[0], left_top[1], right_bottom[0], right_bottom[1]

    def adapt_crop_box(
        self,
        crop_box: tuple[int, int, int, int],
        *,
        source_size: tuple[int, int],
        target_size: tuple[int, int],
    ) -> tuple[int, int, int, int]:
        scale_x = target_size[0] / max(source_size[0], 1)
        scale_y = target_size[1] / max(source_size[1], 1)
        return self.scale_rect(crop_box, scale_x, scale_y)
