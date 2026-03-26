from __future__ import annotations

"""基于内存截图与 AirCV 的模板匹配工具。"""

import argparse
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.image.capture import CaptureError, CaptureFrame, capture_window
from tools.image.preprocess import apply_binary_to_bgr


@dataclass(slots=True)
class ImageMatchResult:
    """描述一次找图执行结果，便于日志、断言和留证图输出。"""

    success: bool
    hwnd: int
    capture_hwnd: int
    mode: str
    backend: str
    search_mode: str
    template_path: Path
    confidence: float
    center: tuple[int, int] | None
    rectangle: tuple[tuple[int, int], tuple[int, int], tuple[int, int], tuple[int, int]] | None
    screen_center: tuple[int, int] | None
    screen_rectangle: tuple[tuple[int, int], tuple[int, int], tuple[int, int], tuple[int, int]] | None
    crop_box: tuple[int, int, int, int]
    width: int
    height: int
    elapsed_ms: float
    attempts: int
    reason: str = ""


_RESULT_IMAGE_FONT_CANDIDATES = (
    Path(r"C:\Windows\Fonts\msyh.ttc"),
    Path(r"C:\Windows\Fonts\simhei.ttf"),
    Path(r"C:\Windows\Fonts\simsun.ttc"),
)
_DEFAULT_MAX_TEMPLATE_SCALE = 3.0
_DEFAULT_MIN_TEMPLATE_SCALE = 1.0 / 3.0
_DEFAULT_SCALE_STEP = 0.1


class AirCVImageMatcher:
    """aircv 图像匹配执行器。"""

    def __init__(self) -> None:
        """初始化延迟加载句柄，避免无谓依赖开销。"""
        self._aircv = None
        self._cv2 = None
        self._np = None

    def _load_aircv(self):
        """按需加载 aircv 模块。

        Returns:
            已导入的 aircv 模块对象。
        """
        if self._aircv is None:
            import aircv as aircv

            self._aircv = aircv
        return self._aircv

    def _load_cv2(self):
        """按需加载 OpenCV 模块。

        Returns:
            已导入的 cv2 模块对象。
        """
        if self._cv2 is None:
            import cv2

            self._cv2 = cv2
        return self._cv2

    def _load_numpy(self):
        """按需加载 numpy 模块。

        Returns:
            已导入的 numpy 模块对象。
        """
        if self._np is None:
            import numpy as np

            self._np = np
        return self._np

    def _decode_template(self, template_path: Path):
        """读取模板图片并解码为 BGR 图像。

        Args:
            template_path: 模板图片路径。

        Returns:
            解码后的模板图像。
        """
        cv2 = self._load_cv2()
        np = self._load_numpy()
        image = cv2.imdecode(np.fromfile(str(template_path), dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise CaptureError(f"failed to load template image: {template_path}")
        return image

    def frame_to_bgr(self, frame: CaptureFrame):
        """将 BGRA 截图帧转换为 BGR 图像。

        Args:
            frame: 内存截图结果。

        Returns:
            适合 OpenCV/AirCV 使用的 BGR 图像数组。
        """
        np = self._load_numpy()
        bgra = np.frombuffer(frame.bgra_bytes, dtype=np.uint8).reshape(frame.height, frame.width, 4)
        return bgra[:, :, :3].copy()

    def _find_template_safe(self, source_image, search_image) -> dict[str, Any] | None:
        """执行一次安全模板匹配，异常时返回空结果。

        Args:
            source_image: 被搜索的大图。
            search_image: 模板图。

        Returns:
            AirCV 原始匹配结果；异常时返回 ``None`` 。
        """
        aircv = self._load_aircv()
        try:
            return aircv.find_template(source_image, search_image)
        except Exception:
            return None

    def _find_template_multiscale(
        self,
        source_image,
        search_image,
        similarity: float,
        min_scale: float,
        max_scale: float,
        scale_step: float,
    ) -> dict[str, Any] | None:
        """执行多尺度模板匹配。

        Args:
            source_image: 当前截图的源图。
            search_image: 模板图。
            similarity: 最低相似度阈值。
            min_scale: 最小缩放倍率。
            max_scale: 最大缩放倍率。
            scale_step: 缩放倍率搜索步长。

        Returns:
            命中的最佳匹配结果；未命中时可能返回最高置信度但未过阈值的结果。
        """
        cv2 = self._load_cv2()
        best_result: dict[str, Any] | None = None
        source_height, source_width = source_image.shape[:2]
        scale_candidates = self._build_scale_candidates(
            source_width=source_width,
            source_height=source_height,
            template_width=search_image.shape[1],
            template_height=search_image.shape[0],
            min_scale=min_scale,
            max_scale=max_scale,
            scale_step=scale_step,
        )

        for scale in scale_candidates:
            if scale == 1.0:
                scaled_search = search_image
            else:
                scaled_width = max(8, int(round(search_image.shape[1] * scale)))
                scaled_height = max(8, int(round(search_image.shape[0] * scale)))
                if scaled_width > source_width or scaled_height > source_height:
                    continue
                interpolation = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
                scaled_search = cv2.resize(search_image, (scaled_width, scaled_height), interpolation=interpolation)

            result = self._find_template_safe(source_image, scaled_search)
            if not result:
                continue
            confidence = float(result.get("confidence", 0.0))
            if confidence < similarity:
                if best_result is None or confidence > float(best_result.get("confidence", 0.0)):
                    best_result = result
                continue

            result["scale"] = scale
            return result

        return best_result

    def _build_scale_candidates(
        self,
        *,
        source_width: int,
        source_height: int,
        template_width: int,
        template_height: int,
        min_scale: float,
        max_scale: float,
        scale_step: float,
    ) -> list[float]:
        """构建多尺度搜索序列。

        Args:
            source_width: 源图宽度。
            source_height: 源图高度。
            template_width: 模板宽度。
            template_height: 模板高度。
            min_scale: 最小缩放倍率。
            max_scale: 最大缩放倍率。
            scale_step: 缩放倍率搜索步长。

        Returns:
            按 1.0 为中心向两侧扩展的尺度列表。
        """
        if min_scale <= 0:
            raise CaptureError(f"min_scale must be > 0, got {min_scale}")
        if max_scale < min_scale:
            raise CaptureError(f"max_scale must be >= min_scale, got min_scale={min_scale}, max_scale={max_scale}")
        if scale_step <= 0:
            raise CaptureError(f"scale_step must be > 0, got {scale_step}")
        max_by_size = min(
            source_width / max(template_width, 1),
            source_height / max(template_height, 1),
            max_scale,
        )
        min_by_size = min_scale
        candidates: list[float] = [1.0]
        current_delta = scale_step
        while (1.0 + current_delta) <= max_by_size or (1.0 - current_delta) >= min_by_size:
            upper = round(1.0 + current_delta, 2)
            lower = round(1.0 - current_delta, 2)
            if upper <= max_by_size:
                candidates.append(upper)
            if lower >= min_by_size:
                candidates.append(lower)
            current_delta = round(current_delta + scale_step, 10)
        return candidates

    def find(
        self,
        *,
        frame: CaptureFrame,
        template_path: Path,
        search_mode: str,
        similarity: float,
        min_scale: float,
        max_scale: float,
        scale_step: float,
        binary_mode: str | None,
        binary_threshold: int,
        binary_block_size: int,
        binary_c: int,
        binary_invert: bool,
    ) -> tuple[float, tuple[int, int] | None, Any | None]:
        """对单帧截图执行模板匹配。

        Args:
            frame: 待匹配的截图帧。
            template_path: 模板路径。
            search_mode: 找图模式，支持同分辨率与多分辨率。
            similarity: 最低相似度阈值。
            min_scale: 最小缩放倍率。
            max_scale: 最大缩放倍率。
            scale_step: 缩放倍率搜索步长。
            binary_mode: 二值化模式。
            binary_threshold: 固定阈值模式使用的阈值。
            binary_block_size: 自适应阈值模式的局部窗口大小。
            binary_c: 自适应阈值模式的常量偏移。
            binary_invert: 是否反相输出二值图。

        Returns:
            置信度、窗口内中心点、窗口内矩形三元组。
        """
        search_image = self._decode_template(template_path)
        source_image = self.frame_to_bgr(frame)
        source_image = apply_binary_to_bgr(
            source_image,
            binary_mode=binary_mode,
            binary_threshold=binary_threshold,
            binary_block_size=binary_block_size,
            binary_c=binary_c,
            binary_invert=binary_invert,
        )
        search_image = apply_binary_to_bgr(
            search_image,
            binary_mode=binary_mode,
            binary_threshold=binary_threshold,
            binary_block_size=binary_block_size,
            binary_c=binary_c,
            binary_invert=binary_invert,
        )

        if search_mode == "same_resolution":
            result = self._find_template_safe(source_image, search_image)
        elif search_mode == "multi_resolution":
            result = self._find_template_multiscale(
                source_image,
                search_image,
                float(similarity),
                float(min_scale),
                float(max_scale),
                float(scale_step),
            )
        else:
            raise CaptureError(f"unsupported search_mode: {search_mode}")

        if not result:
            return 0.0, None, None

        confidence = float(result.get("confidence", 1.0))
        if confidence < float(similarity):
            return confidence, None, result.get("rectangle")

        center = result.get("result")
        rectangle = result.get("rectangle")
        if center is None:
            return confidence, None, rectangle
        return confidence, (int(center[0]), int(center[1])), rectangle


def _normalize_search_mode(search_mode: str | None) -> str:
    """标准化找图模式名称。

    Args:
        search_mode: 用户传入的找图模式。

    Returns:
        标准化后的模式名称。
    """
    if not search_mode:
        return "multi_resolution"
    normalized = search_mode.strip().lower()
    aliases = {
        "multi": "multi_resolution",
        "multi_resolution": "multi_resolution",
        "multi_res": "multi_resolution",
        "different_resolution": "multi_resolution",
        "different": "multi_resolution",
        "same": "same_resolution",
        "same_resolution": "same_resolution",
        "same_res": "same_resolution",
    }
    if normalized not in aliases:
        raise CaptureError(f"unsupported search mode: {search_mode}")
    return aliases[normalized]


def _rect_to_screen(
    rectangle: tuple[tuple[int, int], tuple[int, int], tuple[int, int], tuple[int, int]] | None,
    bounds_left: int,
    bounds_top: int,
    crop_left: int,
    crop_top: int,
) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int], tuple[int, int]] | None:
    """将窗口内矩形坐标转换为屏幕绝对坐标。

    Args:
        rectangle: 窗口内矩形点集。
        bounds_left: 窗口左边界。
        bounds_top: 窗口上边界。
        crop_left: 裁剪区域左偏移。
        crop_top: 裁剪区域上偏移。

    Returns:
        转换后的屏幕矩形点集。
    """
    if rectangle is None:
        return None
    translated = []
    offset_x = bounds_left + crop_left
    offset_y = bounds_top + crop_top
    for x, y in rectangle:
        translated.append((int(x) + offset_x, int(y) + offset_y))
    return tuple(translated)  # type: ignore[return-value]


def build_result_summary_lines(result: ImageMatchResult) -> list[str]:
    """将找图结果格式化为中文摘要文本列表。

    Args:
        result: 找图结果对象。

    Returns:
        可直接打印或绘制的中文文本列表。
    """
    return [
        f"匹配成功={result.success}",
        f"输入句柄={result.hwnd}",
        f"实际截图句柄={result.capture_hwnd}",
        f"目标图片={result.template_path}",
        f"截图模式={result.mode}",
        f"截图后端={result.backend}",
        f"找图模式={result.search_mode}",
        f"搜索区域={result.crop_box}",
        f"截图宽度={result.width}",
        f"截图高度={result.height}",
        f"尝试次数={result.attempts}",
        f"耗时毫秒={result.elapsed_ms:.1f}",
        f"相似度={result.confidence:.3f}",
        f"窗口内中心点={result.center}",
        f"屏幕中心点={result.screen_center}",
        f"窗口内矩形={result.rectangle}",
        f"屏幕矩形={result.screen_rectangle}",
    ]


def _resolve_result_image_path(
    out_result_iamge: str | Path | None,
    out_result_image: str | Path | None,
) -> Path | None:
    """解析结果留证图路径，兼容历史拼写参数名。

    Args:
        out_result_iamge: 旧拼写的结果图路径参数。
        out_result_image: 新拼写的结果图路径参数。

    Returns:
        统一后的结果图路径；未提供则返回 ``None`` 。
    """
    raw_path = out_result_image if out_result_image else out_result_iamge
    if not raw_path:
        return None
    return Path(raw_path).expanduser().resolve()


def _load_result_font(font_size: int):
    """加载结果图绘制所需的中文字体。

    Args:
        font_size: 期望字号。

    Returns:
        Pillow 字体对象。
    """
    from PIL import ImageFont

    for font_path in _RESULT_IMAGE_FONT_CANDIDATES:
        if font_path.exists():
            return ImageFont.truetype(str(font_path), font_size)
    return ImageFont.load_default()


def save_match_result_image(
    *,
    frame: CaptureFrame,
    result: ImageMatchResult,
    output_path: str | Path,
) -> Path:
    """将匹配结果绘制到截图并保存到指定路径。

    Args:
        frame: 原始内存截图帧。
        result: 匹配结果对象。
        output_path: 结果图保存路径。

    Returns:
        实际保存后的绝对路径。
    """
    from PIL import Image, ImageDraw

    image = Image.frombytes("RGBA", (frame.width, frame.height), frame.bgra_bytes, "raw", "BGRA")
    draw = ImageDraw.Draw(image, "RGBA")

    if result.rectangle:
        draw.polygon(result.rectangle, outline=(255, 64, 64, 255), width=4)
    if result.center:
        center_x, center_y = result.center
        cross_half = 10
        draw.line((center_x - cross_half, center_y, center_x + cross_half, center_y), fill=(255, 64, 64, 255), width=3)
        draw.line((center_x, center_y - cross_half, center_x, center_y + cross_half), fill=(255, 64, 64, 255), width=3)

    lines = build_result_summary_lines(result)
    if not result.success and result.reason:
        lines.append(f"失败原因={result.reason}")

    font = _load_result_font(font_size=max(16, min(24, frame.width // 80)))
    padding = 12
    line_gap = 6
    text_heights: list[int] = []
    text_width = 0
    for line in lines:
        left, top, right, bottom = draw.textbbox((0, 0), line, font=font)
        text_width = max(text_width, right - left)
        text_heights.append(bottom - top)
    panel_width = min(frame.width, text_width + padding * 2)
    panel_height = min(frame.height, sum(text_heights) + line_gap * max(len(lines) - 1, 0) + padding * 2)
    panel_left = max(0, frame.width - panel_width - padding)
    panel_top = padding
    panel_right = min(frame.width, panel_left + panel_width)
    panel_bottom = min(frame.height, panel_top + panel_height)
    draw.rounded_rectangle(
        (panel_left, panel_top, panel_right, panel_bottom),
        radius=10,
        fill=(0, 0, 0, 180),
        outline=(255, 255, 255, 200),
        width=2,
    )

    text_x = panel_left + padding
    text_y = panel_top + padding
    for index, line in enumerate(lines):
        draw.text((text_x, text_y), line, font=font, fill=(255, 255, 255, 255))
        text_y += text_heights[index] + line_gap

    target_path = Path(output_path).expanduser().resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(target_path)
    return target_path


def find_image_in_window(
    *,
    hwnd: int | str,
    template_path: str | Path,
    mode: str | None = None,
    search_mode: str | None = None,
    x1: int | None = None,
    y1: int | None = None,
    x2: int | None = None,
    y2: int | None = None,
    similarity: float = 0.7,
    min_scale: float = _DEFAULT_MIN_TEMPLATE_SCALE,
    max_scale: float = _DEFAULT_MAX_TEMPLATE_SCALE,
    scale_step: float = _DEFAULT_SCALE_STEP,
    binary_mode: str | None = None,
    binary_threshold: int = 127,
    binary_block_size: int = 31,
    binary_c: int = 11,
    binary_invert: bool = False,
    timeout_ms: int = 3000,
    interval_ms: int = 200,
    client_area_only: bool = False,
    dll_path: str | Path | None = None,
    out_result_image: str | Path | None = None,
    out_result_iamge: str | Path | None = None,
) -> ImageMatchResult:
    """在指定窗口中查找模板图片。

    Args:
        hwnd: 目标窗口句柄，支持十进制和十六进制字符串。
        template_path: 模板图片路径。
        mode: 截图模式，留空时自动回退。
        search_mode: 找图模式，支持 `multi_resolution` 与 `same_resolution`。
        x1: 搜索区域左边界，相对截图左上角。
        y1: 搜索区域上边界，相对截图左上角。
        x2: 搜索区域右边界，相对截图左上角。
        y2: 搜索区域下边界，相对截图左上角。
        similarity: 最低相似度阈值。
        min_scale: 多分辨率搜索最小缩放倍率。
        max_scale: 多分辨率搜索最大缩放倍率。
        scale_step: 多分辨率搜索缩放步长。
        binary_mode: 二值化模式。默认不启用；支持 ``smart``、``otsu``、
            ``adaptive``、``fixed`` 。
        binary_threshold: 固定阈值模式使用的阈值。
        binary_block_size: 自适应阈值模式的局部窗口大小。
        binary_c: 自适应阈值模式的常量偏移。
        binary_invert: 是否反相输出二值图。
        timeout_ms: 查找超时时间，单位毫秒。
        interval_ms: 重试间隔，单位毫秒。
        client_area_only: 是否只截取客户区。
        dll_path: ds.dll 路径，留空时自动查找。
        out_result_image: 结果留证图路径。
        out_result_iamge: 兼容旧拼写的结果留证图路径。

    Returns:
        包含匹配状态、坐标、截图信息与耗时信息的结果对象。
    """
    matcher = AirCVImageMatcher()
    search_mode_name = _normalize_search_mode(search_mode)
    template = Path(template_path).expanduser().resolve()
    result_image_path = _resolve_result_image_path(out_result_iamge, out_result_image)
    if not template.exists():
        raise FileNotFoundError(template)

    started_at = time.perf_counter()
    attempts = 0
    last_reason = "image not found"
    last_frame: CaptureFrame | None = None

    while True:
        attempts += 1
        last_frame = capture_window(
            hwnd=hwnd,
            mode=mode,
            x1=x1,
            y1=y1,
            x2=x2,
            y2=y2,
            timeout_ms=max(int(timeout_ms), 100),
            client_area_only=client_area_only,
            dll_path=dll_path,
        )
        confidence, center, rectangle = matcher.find(
            frame=last_frame,
            template_path=template,
            search_mode=search_mode_name,
            similarity=similarity,
            min_scale=min_scale,
            max_scale=max_scale,
            scale_step=scale_step,
            binary_mode=binary_mode,
            binary_threshold=binary_threshold,
            binary_block_size=binary_block_size,
            binary_c=binary_c,
            binary_invert=binary_invert,
        )
        elapsed_ms = (time.perf_counter() - started_at) * 1000
        if center is not None:
            screen_center = (
                last_frame.bounds.left + last_frame.crop_box[0] + center[0],
                last_frame.bounds.top + last_frame.crop_box[1] + center[1],
            )
            screen_rectangle = _rect_to_screen(
                rectangle,
                last_frame.bounds.left,
                last_frame.bounds.top,
                last_frame.crop_box[0],
                last_frame.crop_box[1],
            )
            result = ImageMatchResult(
                success=True,
                hwnd=last_frame.hwnd,
                capture_hwnd=last_frame.capture_hwnd,
                mode=last_frame.used_mode,
                backend=last_frame.backend,
                search_mode=search_mode_name,
                template_path=template,
                confidence=confidence,
                center=center,
                rectangle=rectangle,
                screen_center=screen_center,
                screen_rectangle=screen_rectangle,
                crop_box=last_frame.crop_box,
                width=last_frame.width,
                height=last_frame.height,
                elapsed_ms=elapsed_ms,
                attempts=attempts,
            )
            if result_image_path is not None:
                save_match_result_image(frame=last_frame, result=result, output_path=result_image_path)
            return result

        last_reason = f"image not found, confidence={confidence:.3f}"
        if elapsed_ms >= timeout_ms:
            break
        time.sleep(max(interval_ms, 10) / 1000.0)

    if last_frame is None:
        raise CaptureError("capture did not start")
    result = ImageMatchResult(
        success=False,
        hwnd=last_frame.hwnd,
        capture_hwnd=last_frame.capture_hwnd,
        mode=last_frame.used_mode,
        backend=last_frame.backend,
        search_mode=search_mode_name,
        template_path=template,
        confidence=0.0,
        center=None,
        rectangle=None,
        screen_center=None,
        screen_rectangle=None,
        crop_box=last_frame.crop_box,
        width=last_frame.width,
        height=last_frame.height,
        elapsed_ms=(time.perf_counter() - started_at) * 1000,
        attempts=attempts,
        reason=last_reason,
    )
    if result_image_path is not None:
        save_match_result_image(frame=last_frame, result=result, output_path=result_image_path)
    return result


def build_arg_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。

    Returns:
        已配置完成的命令行参数解析器。
    """
    parser = argparse.ArgumentParser(description="Capture window to memory and find template by aircv")
    parser.add_argument("--hwnd", required=True, help="window handle, supports decimal or hex")
    parser.add_argument("--image", required=True, help="template image path")
    parser.add_argument("--mode", "--model", dest="mode", default=None, help="capture mode, empty means fallback")
    parser.add_argument(
        "--search-mode",
        default=None,
        help="multi_resolution(default) or same_resolution",
    )
    parser.add_argument("--x1", type=int, default=None, help="crop left, relative to captured image")
    parser.add_argument("--y1", type=int, default=None, help="crop top, relative to captured image")
    parser.add_argument("--x2", type=int, default=None, help="crop right, relative to captured image")
    parser.add_argument("--y2", type=int, default=None, help="crop bottom, relative to captured image")
    parser.add_argument("--similarity", type=float, default=0.7, help="minimum accepted similarity")
    parser.add_argument("--min-scale", type=float, default=_DEFAULT_MIN_TEMPLATE_SCALE, help="minimum template scale in multi_resolution mode")
    parser.add_argument("--max-scale", type=float, default=_DEFAULT_MAX_TEMPLATE_SCALE, help="maximum template scale in multi_resolution mode")
    parser.add_argument("--scale-step", type=float, default=_DEFAULT_SCALE_STEP, help="template scale search step in multi_resolution mode")
    parser.add_argument("--binary-mode", default=None, help="binary mode: smart / otsu / adaptive / fixed")
    parser.add_argument("--binary-threshold", type=int, default=127, help="binary threshold in fixed mode")
    parser.add_argument("--binary-block-size", type=int, default=31, help="adaptive binary block size")
    parser.add_argument("--binary-c", type=int, default=11, help="adaptive binary constant c")
    parser.add_argument("--binary-invert", action="store_true", help="invert binary colors")
    parser.add_argument("--timeout-ms", type=int, default=3000, help="find timeout in milliseconds")
    parser.add_argument("--interval-ms", type=int, default=200, help="retry interval in milliseconds")
    parser.add_argument("--client-area-only", action="store_true", help="capture client area only")
    parser.add_argument(
        "--out-result-image",
        "--out-result-iamge",
        dest="out_result_iamge",
        default=None,
        help="optional output image path, writes screenshot with result overlay",
    )
    return parser


def main() -> None:
    """找图命令行入口。

    负责解析参数、执行找图并输出中文结果摘要。
    """
    parser = build_arg_parser()
    args = parser.parse_args()
    result = find_image_in_window(
        hwnd=args.hwnd,
        template_path=args.image,
        mode=args.mode,
        search_mode=args.search_mode,
        x1=args.x1,
        y1=args.y1,
        x2=args.x2,
        y2=args.y2,
        similarity=args.similarity,
        min_scale=args.min_scale,
        max_scale=args.max_scale,
        scale_step=args.scale_step,
        binary_mode=args.binary_mode,
        binary_threshold=args.binary_threshold,
        binary_block_size=args.binary_block_size,
        binary_c=args.binary_c,
        binary_invert=args.binary_invert,
        timeout_ms=args.timeout_ms,
        interval_ms=args.interval_ms,
        client_area_only=args.client_area_only,
        out_result_iamge=args.out_result_iamge,
    )
    for line in build_result_summary_lines(result):
        print(line)
    if not result.success:
        print(f"失败原因={result.reason}")
