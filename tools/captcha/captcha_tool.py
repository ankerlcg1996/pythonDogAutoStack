from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tools.image.capture import CaptureError, CaptureFrame, capture_window


@dataclass(slots=True)
class CaptchaResult:
    """验证码识别结果。"""

    success: bool
    text: str
    elapsed_ms: float
    source: str
    image_width: int
    image_height: int
    reason: str = ""
    hwnd: int = 0
    crop_box: tuple[int, int, int, int] = (0, 0, 0, 0)


@dataclass(slots=True)
class SlideMatchResult:
    """滑块验证码匹配结果。"""

    success: bool
    x: int
    y: int
    width: int
    height: int
    elapsed_ms: float
    reason: str = ""
    payload: dict[str, Any] = field(default_factory=dict)


def _frame_to_bgr(frame: CaptureFrame):
    import numpy as np

    bgra = np.frombuffer(frame.bgra_bytes, dtype=np.uint8).reshape(frame.height, frame.width, 4)
    return bgra[:, :, :3].copy()


def _bgr_to_png_bytes(image) -> bytes:
    import cv2

    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise CaptureError("验证码图像编码失败")
    return encoded.tobytes()


def _save_bgr_image(image, output_path: str | Path) -> Path:
    target_path = Path(output_path).expanduser().resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(_bgr_to_png_bytes(image))
    return target_path


class DDDDOCRTool:
    """ddddocr 验证码识别工具封装。"""

    def __init__(self, *, beta: bool = False, show_ad: bool = False) -> None:
        self.beta = bool(beta)
        self.show_ad = bool(show_ad)
        self._engine = None

    def _load_engine(self):
        if self._engine is None:
            try:
                import ddddocr
            except Exception as exc:  # pragma: no cover - runtime environment dependent
                raise RuntimeError(f"ddddocr 引擎加载失败: {exc}") from exc

            self._engine = ddddocr.DdddOcr(beta=self.beta, show_ad=self.show_ad)
        return self._engine

    def classify_bytes(self, image_bytes: bytes) -> CaptchaResult:
        started_at = time.perf_counter()
        if not image_bytes:
            return CaptchaResult(
                success=False,
                text="",
                elapsed_ms=0.0,
                source="bytes",
                image_width=0,
                image_height=0,
                reason="empty image bytes",
            )

        engine = self._load_engine()
        try:
            text = str(engine.classification(image_bytes) or "").strip()
        except Exception as exc:
            raise CaptureError(f"ddddocr 分类识别失败: {exc}") from exc

        return CaptchaResult(
            success=bool(text),
            text=text,
            elapsed_ms=(time.perf_counter() - started_at) * 1000,
            source="bytes",
            image_width=0,
            image_height=0,
            reason="" if text else "captcha returned empty text",
        )

    def classify_file(self, image_path: str | Path) -> CaptchaResult:
        path = Path(image_path).expanduser().resolve()
        result = self.classify_bytes(path.read_bytes())
        result.source = str(path)
        return result

    def classify_bgr(self, image) -> CaptchaResult:
        started_at = time.perf_counter()
        image_height, image_width = image.shape[:2]
        png_bytes = _bgr_to_png_bytes(image)
        result = self.classify_bytes(png_bytes)
        result.elapsed_ms = (time.perf_counter() - started_at) * 1000
        result.source = "numpy_bgr"
        result.image_width = int(image_width)
        result.image_height = int(image_height)
        return result

    def classify_window(
        self,
        *,
        hwnd: int | str,
        mode: str | None = None,
        x1: int | None = None,
        y1: int | None = None,
        x2: int | None = None,
        y2: int | None = None,
        client_area_only: bool = False,
        dll_path: str | Path | None = None,
        out_image: str | Path | None = None,
    ) -> CaptchaResult:
        frame = capture_window(
            hwnd=hwnd,
            mode=mode,
            x1=x1,
            y1=y1,
            x2=x2,
            y2=y2,
            client_area_only=client_area_only,
            dll_path=dll_path,
            timeout_ms=3000,
        )
        image = _frame_to_bgr(frame)
        if out_image:
            _save_bgr_image(image, out_image)
        result = self.classify_bgr(image)
        result.source = "window_capture"
        result.hwnd = int(frame.hwnd)
        result.crop_box = tuple(frame.crop_box)
        return result

    def slide_match_bytes(
        self,
        *,
        target_bytes: bytes,
        background_bytes: bytes,
        simple_target: bool = False,
    ) -> SlideMatchResult:
        started_at = time.perf_counter()
        engine = self._load_engine()
        try:
            payload = engine.slide_match(target_bytes, background_bytes, simple_target=simple_target) or {}
        except Exception as exc:
            raise CaptureError(f"ddddocr 滑块匹配失败: {exc}") from exc

        target_box = payload.get("target") or [0, 0, 0, 0]
        x = int(target_box[0]) if len(target_box) > 0 else 0
        y = int(target_box[1]) if len(target_box) > 1 else 0
        width = int(target_box[2]) if len(target_box) > 2 else 0
        height = int(target_box[3]) if len(target_box) > 3 else 0
        success = bool(width > 0 or height > 0 or x > 0 or y > 0)
        return SlideMatchResult(
            success=success,
            x=x,
            y=y,
            width=width,
            height=height,
            elapsed_ms=(time.perf_counter() - started_at) * 1000,
            reason="" if success else "slide target not found",
            payload=dict(payload),
        )

    def slide_match_files(
        self,
        *,
        target_path: str | Path,
        background_path: str | Path,
        simple_target: bool = False,
    ) -> SlideMatchResult:
        target_bytes = Path(target_path).expanduser().resolve().read_bytes()
        background_bytes = Path(background_path).expanduser().resolve().read_bytes()
        return self.slide_match_bytes(
            target_bytes=target_bytes,
            background_bytes=background_bytes,
            simple_target=simple_target,
        )


_DEFAULT_TOOL = DDDDOCRTool()


def classify_captcha(image_bytes: bytes) -> CaptchaResult:
    return _DEFAULT_TOOL.classify_bytes(image_bytes)


def classify_captcha_file(image_path: str | Path) -> CaptchaResult:
    return _DEFAULT_TOOL.classify_file(image_path)


def classify_captcha_window(
    *,
    hwnd: int | str,
    mode: str | None = None,
    x1: int | None = None,
    y1: int | None = None,
    x2: int | None = None,
    y2: int | None = None,
    client_area_only: bool = False,
    dll_path: str | Path | None = None,
    out_image: str | Path | None = None,
) -> CaptchaResult:
    return _DEFAULT_TOOL.classify_window(
        hwnd=hwnd,
        mode=mode,
        x1=x1,
        y1=y1,
        x2=x2,
        y2=y2,
        client_area_only=client_area_only,
        dll_path=dll_path,
        out_image=out_image,
    )


def match_slide_captcha(
    *,
    target_bytes: bytes,
    background_bytes: bytes,
    simple_target: bool = False,
) -> SlideMatchResult:
    return _DEFAULT_TOOL.slide_match_bytes(
        target_bytes=target_bytes,
        background_bytes=background_bytes,
        simple_target=simple_target,
    )
