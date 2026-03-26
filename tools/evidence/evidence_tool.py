from __future__ import annotations

from datetime import datetime
from pathlib import Path


class EvidenceTool:
    """统一留证工具，负责组织截图和结果图输出。"""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        self.base_dir = Path(base_dir or Path.cwd() / "temp" / "evidence").resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def build_path(self, category: str, name: str, suffix: str = ".png") -> Path:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        target_dir = self.base_dir / category
        target_dir.mkdir(parents=True, exist_ok=True)
        return target_dir / f"{timestamp}_{name}{suffix}"

    def save_capture(self, *, hwnd: int | str, name: str, mode: str | None = None, **kwargs) -> Path:
        from tools.image import capture_window_to_bmp

        output_path = self.build_path("capture", name, suffix=".bmp")
        capture_window_to_bmp(hwnd=hwnd, output_path=output_path, mode=mode, **kwargs)
        return output_path

    def save_image_match(self, *, name: str, **kwargs):
        from tools.image import find_image_in_window

        output_path = self.build_path("image_match", name)
        result = find_image_in_window(out_result_image=output_path, **kwargs)
        return result, output_path

    def save_ocr_match(self, *, name: str, target_text: str | None = None, target_texts=None, **kwargs):
        from tools.ocr import find_str, find_strAry

        output_path = self.build_path("ocr_match", name)
        if target_text is not None:
            result = find_str(target_text=target_text, out_result_image=output_path, **kwargs)
        else:
            result = find_strAry(target_texts=target_texts, out_result_image=output_path, **kwargs)
        return result, output_path
