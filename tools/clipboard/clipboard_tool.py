from __future__ import annotations

import io
from pathlib import Path


class ClipboardTool:
    """剪贴板文本与图片工具。"""

    def _load_clipboard(self):
        import win32clipboard

        return win32clipboard

    def _load_win32con(self):
        import win32con

        return win32con

    def clear(self) -> None:
        win32clipboard = self._load_clipboard()
        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
        finally:
            win32clipboard.CloseClipboard()

    def set_text(self, text: str) -> None:
        win32clipboard = self._load_clipboard()
        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(text)
        finally:
            win32clipboard.CloseClipboard()

    def get_text(self) -> str:
        win32clipboard = self._load_clipboard()
        win32clipboard.OpenClipboard()
        try:
            if not win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_UNICODETEXT):
                return ""
            return str(win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT))
        finally:
            win32clipboard.CloseClipboard()

    def set_image_from_file(self, path: str | Path) -> None:
        from PIL import Image

        win32clipboard = self._load_clipboard()
        image = Image.open(Path(path).expanduser().resolve()).convert("RGB")
        buffer = io.BytesIO()
        image.save(buffer, "BMP")
        data = buffer.getvalue()[14:]
        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(self._load_win32con().CF_DIB, data)
        finally:
            win32clipboard.CloseClipboard()

    def paste_text(self, *, hwnd: int | str | None = None, mode: str = "auto") -> bool:
        from tools.input import hotkey

        result = hotkey(hwnd=hwnd, keys=["ctrl", "v"], mode=mode, allow_foreground_fallback=True)
        return result.success
