from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class AssertionCheckResult:
    passed: bool
    assertion: str
    detail: str = ""
    payload: dict | None = None


class AssertionTool:
    """统一断言工具层。"""

    def assert_image_exists(self, **kwargs) -> AssertionCheckResult:
        from tools.image import find_image_in_window

        result = find_image_in_window(**kwargs)
        return AssertionCheckResult(result.success, "assert_image_exists", result.reason, {"result": result})

    def assert_image_disappears(self, **kwargs) -> AssertionCheckResult:
        from tools.image import find_image_in_window

        result = find_image_in_window(**kwargs)
        return AssertionCheckResult(not result.success, "assert_image_disappears", result.reason, {"result": result})

    def assert_text_exists(self, *, target_text: str, **kwargs) -> AssertionCheckResult:
        from tools.ocr import find_str

        result = find_str(target_text=target_text, **kwargs)
        return AssertionCheckResult(result.success, "assert_text_exists", result.reason, {"result": result})

    def assert_text_disappears(self, *, target_text: str, **kwargs) -> AssertionCheckResult:
        from tools.ocr import find_str

        result = find_str(target_text=target_text, **kwargs)
        return AssertionCheckResult(not result.success, "assert_text_disappears", result.reason, {"result": result})

    def assert_window_exists(self, **kwargs) -> AssertionCheckResult:
        from tools.window import find_windows

        results = find_windows(**kwargs)
        return AssertionCheckResult(bool(results), "assert_window_exists", f"count={len(results)}", {"results": results})

    def assert_window_visible(self, hwnd: int | str) -> AssertionCheckResult:
        from tools.window import is_window_visible

        visible = is_window_visible(hwnd)
        return AssertionCheckResult(bool(visible), "assert_window_visible", f"visible={visible}", {"hwnd": hwnd})

    def assert_region_changed(self, *, before_frame, after_frame, threshold: float = 10.0) -> AssertionCheckResult:
        import numpy as np

        before = np.frombuffer(before_frame.bgra_bytes, dtype=np.uint8)
        after = np.frombuffer(after_frame.bgra_bytes, dtype=np.uint8)
        min_length = min(len(before), len(after))
        if min_length == 0:
            return AssertionCheckResult(False, "assert_region_changed", "empty frame")
        diff = float(np.mean(np.abs(before[:min_length].astype(np.int16) - after[:min_length].astype(np.int16))))
        return AssertionCheckResult(diff >= threshold, "assert_region_changed", f"mean_diff={diff:.3f}", {"mean_diff": diff})

    def assert_color_value(
        self,
        *,
        frame,
        x: int,
        y: int,
        expected_bgr: tuple[int, int, int],
        tolerance: int = 10,
    ) -> AssertionCheckResult:
        import numpy as np

        image = np.frombuffer(frame.bgra_bytes, dtype=np.uint8).reshape(frame.height, frame.width, 4)
        pixel = tuple(int(value) for value in image[y, x, :3])
        delta = max(abs(pixel[index] - expected_bgr[index]) for index in range(3))
        return AssertionCheckResult(delta <= tolerance, "assert_color_value", f"pixel={pixel}, delta={delta}", {"pixel": pixel, "delta": delta})
