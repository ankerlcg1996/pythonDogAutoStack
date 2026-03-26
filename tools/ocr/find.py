from __future__ import annotations

"""基于窗口内存截图与 RapidOCR 的文本查找工具。"""

import difflib
import time
from dataclasses import dataclass
from pathlib import Path

from tools.image.capture import CaptureError, CaptureFrame, capture_window
from tools.image.preprocess import apply_binary_to_bgr
from tools.ocr.rapidocr_tool import OCRBox, RapidOCRTool

_RESULT_IMAGE_FONT_CANDIDATES = (
    Path(r"C:\Windows\Fonts\msyh.ttc"),
    Path(r"C:\Windows\Fonts\simhei.ttf"),
    Path(r"C:\Windows\Fonts\simsun.ttc"),
)


@dataclass(slots=True)
class OCRTextMatch:
    """单条 OCR 文本结果。"""

    text: str
    ocr_score: float
    text_similarity: float
    matched_target: str | None
    center: tuple[int, int]
    screen_center: tuple[int, int]
    rectangle: tuple[tuple[int, int], tuple[int, int], tuple[int, int], tuple[int, int]]
    screen_rectangle: tuple[tuple[int, int], tuple[int, int], tuple[int, int], tuple[int, int]]


@dataclass(slots=True)
class OCRSearchResult:
    """OCR 查找结果。"""

    success: bool
    hwnd: int
    capture_hwnd: int
    mode: str
    backend: str
    target_texts: tuple[str, ...]
    crop_box: tuple[int, int, int, int]
    width: int
    height: int
    ocr_input_width: int
    ocr_input_height: int
    resize_scale: float
    elapsed_ms: float
    attempts: int
    all_results: list[OCRTextMatch]
    matches: list[OCRTextMatch]
    reason: str = ""

    @property
    def best_match(self) -> OCRTextMatch | None:
        """返回最优匹配结果。"""
        return self.matches[0] if self.matches else None


def _normalize_text(text: str) -> str:
    """标准化文本，用于模糊匹配。

    Args:
        text: 原始文本。

    Returns:
        去空白并转小写后的文本。
    """
    return "".join(str(text).split()).lower()


def _calc_text_similarity(source_text: str, target_text: str) -> float:
    """计算两段文本的相似度。

    Args:
        source_text: OCR 识别文本。
        target_text: 目标文本。

    Returns:
        `0.0 ~ 1.0` 之间的文本相似度。
    """
    normalized_source = _normalize_text(source_text)
    normalized_target = _normalize_text(target_text)
    if not normalized_source and not normalized_target:
        return 1.0
    if not normalized_source or not normalized_target:
        return 0.0
    return difflib.SequenceMatcher(None, normalized_source, normalized_target).ratio()


def _frame_to_bgr(frame: CaptureFrame):
    """将截图帧转换为 BGR 图像。

    Args:
        frame: 内存截图结果。

    Returns:
        可供 RapidOCR 使用的 BGR 图像数组。
    """
    import numpy as np

    bgra = np.frombuffer(frame.bgra_bytes, dtype=np.uint8).reshape(frame.height, frame.width, 4)
    return bgra[:, :, :3].copy()


def _resize_bgr_image(image, resize_scale: float):
    """按指定缩放比例调整 BGR 图像尺寸。

    Args:
        image: 原始 BGR 图像。
        resize_scale: OCR 输入缩放比例。``1.0`` 表示保持原始尺寸。

    Returns:
        缩放后的 BGR 图像。
    """
    if resize_scale <= 0:
        raise CaptureError(f"resize_scale must be > 0, got {resize_scale}")
    if abs(resize_scale - 1.0) < 1e-9:
        return image

    import cv2

    source_height, source_width = image.shape[:2]
    resized_width = max(1, int(round(source_width * resize_scale)))
    resized_height = max(1, int(round(source_height * resize_scale)))
    interpolation = cv2.INTER_AREA if resize_scale < 1.0 else cv2.INTER_LINEAR
    return cv2.resize(image, (resized_width, resized_height), interpolation=interpolation)


def _prepare_ocr_image(
    *,
    frame: CaptureFrame,
    resize_scale: float,
    binary_mode: str | None,
    binary_threshold: int,
    binary_block_size: int,
    binary_c: int,
    binary_invert: bool,
):
    """将截图帧转换为 OCR 可用图像，并按需执行二值化。

    Args:
        frame: 内存截图结果。
        resize_scale: OCR 输入缩放比例。默认 ``1.0`` 表示原始尺寸。
        binary_mode: 二值化模式。
        binary_threshold: 固定阈值模式使用的阈值。
        binary_block_size: 自适应阈值模式的局部窗口大小。
        binary_c: 自适应阈值模式的常量偏移。
        binary_invert: 是否反相输出二值图。

    Returns:
        预处理后的 BGR 图像数组。
    """
    bgr = _frame_to_bgr(frame)
    resized_bgr = _resize_bgr_image(bgr, resize_scale)
    return apply_binary_to_bgr(
        resized_bgr,
        binary_mode=binary_mode,
        binary_threshold=binary_threshold,
        binary_block_size=binary_block_size,
        binary_c=binary_c,
        binary_invert=binary_invert,
    )


def _to_rectangle(box: list[list[float]]) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int], tuple[int, int]]:
    """将 OCR 框转换为整数矩形点集。"""
    points = []
    for point in box[:4]:
        points.append((int(round(point[0])), int(round(point[1]))))
    while len(points) < 4:
        points.append(points[-1] if points else (0, 0))
    return tuple(points[:4])  # type: ignore[return-value]


def _rect_to_screen(
    rectangle: tuple[tuple[int, int], tuple[int, int], tuple[int, int], tuple[int, int]],
    bounds_left: int,
    bounds_top: int,
    crop_left: int,
    crop_top: int,
) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int], tuple[int, int]]:
    """将窗口内坐标转换为屏幕绝对坐标。"""
    translated = []
    offset_x = bounds_left + crop_left
    offset_y = bounds_top + crop_top
    for x, y in rectangle:
        translated.append((int(x) + offset_x, int(y) + offset_y))
    return tuple(translated)  # type: ignore[return-value]


def _rect_center(rectangle: tuple[tuple[int, int], tuple[int, int], tuple[int, int], tuple[int, int]]) -> tuple[int, int]:
    """计算矩形中心点。"""
    xs = [point[0] for point in rectangle]
    ys = [point[1] for point in rectangle]
    return int(round(sum(xs) / len(xs))), int(round(sum(ys) / len(ys)))


def _build_text_matches(
    *,
    frame: CaptureFrame,
    ocr_boxes: list[OCRBox],
    target_texts: tuple[str, ...],
    resize_scale: float,
) -> list[OCRTextMatch]:
    """将 OCR 原始结果转换为统一匹配结果。

    Args:
        frame: 当前截图帧。
        ocr_boxes: RapidOCR 原始结果。
        target_texts: 目标字符串集合。
        resize_scale: OCR 输入缩放比例。用于把识别框换算回原截图坐标。

    Returns:
        统一结构化后的 OCR 结果列表。
    """
    results: list[OCRTextMatch] = []
    coordinate_scale = resize_scale if resize_scale > 0 else 1.0
    for item in ocr_boxes:
        scaled_rectangle = _to_rectangle(item.box)
        if abs(coordinate_scale - 1.0) < 1e-9:
            rectangle = scaled_rectangle
        else:
            rectangle = tuple(
                (
                    int(round(point[0] / coordinate_scale)),
                    int(round(point[1] / coordinate_scale)),
                )
                for point in scaled_rectangle
            )  # type: ignore[assignment]
        center = _rect_center(rectangle)
        screen_center = (
            frame.bounds.left + frame.crop_box[0] + center[0],
            frame.bounds.top + frame.crop_box[1] + center[1],
        )
        screen_rectangle = _rect_to_screen(
            rectangle,
            frame.bounds.left,
            frame.bounds.top,
            frame.crop_box[0],
            frame.crop_box[1],
        )

        best_target: str | None = None
        best_similarity = 1.0 if not target_texts else 0.0
        for target in target_texts:
            similarity = _calc_text_similarity(item.text, target)
            if similarity > best_similarity:
                best_similarity = similarity
                best_target = target

        results.append(
            OCRTextMatch(
                text=item.text,
                ocr_score=item.score,
                text_similarity=best_similarity,
                matched_target=best_target,
                center=center,
                screen_center=screen_center,
                rectangle=rectangle,
                screen_rectangle=screen_rectangle,
            )
        )
    return results


def _resolve_result_image_path(
    out_result_iamge: str | Path | None,
    out_result_image: str | Path | None,
) -> Path | None:
    """解析结果留证图路径，兼容历史拼写。"""
    raw_path = out_result_image if out_result_image else out_result_iamge
    if not raw_path:
        return None
    return Path(raw_path).expanduser().resolve()


def _load_result_font(font_size: int):
    """加载结果图绘制字体。"""
    from PIL import ImageFont

    for font_path in _RESULT_IMAGE_FONT_CANDIDATES:
        if font_path.exists():
            return ImageFont.truetype(str(font_path), font_size)
    return ImageFont.load_default()


def build_ocr_result_summary_lines(result: OCRSearchResult) -> list[str]:
    """生成 OCR 查找结果摘要文本。"""
    best_match = result.best_match
    return [
        f"匹配成功={result.success}",
        f"输入句柄={result.hwnd}",
        f"实际截图句柄={result.capture_hwnd}",
        f"目标字符串数组={list(result.target_texts)}",
        f"截图模式={result.mode}",
        f"截图后端={result.backend}",
        f"搜索区域={result.crop_box}",
        f"截图宽度={result.width}",
        f"截图高度={result.height}",
        f"OCR输入宽度={result.ocr_input_width}",
        f"OCR输入高度={result.ocr_input_height}",
        f"OCR缩放比例={result.resize_scale:.3f}",
        f"尝试次数={result.attempts}",
        f"耗时毫秒={result.elapsed_ms:.1f}",
        f"OCR结果数量={len(result.all_results)}",
        f"命中数量={len(result.matches)}",
        f"最佳命中文本={best_match.text if best_match else None}",
        f"最佳目标文本={best_match.matched_target if best_match else None}",
        f"最佳文本相似度={best_match.text_similarity:.3f}" if best_match else "最佳文本相似度=None",
        f"最佳OCR置信度={best_match.ocr_score:.3f}" if best_match else "最佳OCR置信度=None",
        f"最佳窗口内中心点={best_match.center if best_match else None}",
        f"最佳屏幕中心点={best_match.screen_center if best_match else None}",
    ]


def save_ocr_result_image(
    *,
    frame: CaptureFrame,
    result: OCRSearchResult,
    output_path: str | Path,
    base_bgr_image=None,
) -> Path:
    """绘制 OCR 命中结果图。

    Args:
        frame: 原始截图帧。
        result: OCR 查找结果。
        output_path: 结果图路径。
        base_bgr_image: 可选的底图 BGR 图像。传入后优先使用该底图绘制，
            适合输出二值化后的 OCR 输入图。

    Returns:
        实际输出路径。
    """
    from PIL import Image, ImageDraw

    display_scale_x = 1.0
    display_scale_y = 1.0
    if base_bgr_image is None:
        image = Image.frombytes("RGBA", (frame.width, frame.height), frame.bgra_bytes, "raw", "BGRA")
    else:
        display_height, display_width = base_bgr_image.shape[:2]
        display_scale_x = display_width / max(frame.width, 1)
        display_scale_y = display_height / max(frame.height, 1)
        image = Image.fromarray(base_bgr_image[:, :, ::-1]).convert("RGBA")
    draw = ImageDraw.Draw(image, "RGBA")
    font = _load_result_font(font_size=max(16, min(24, image.width // 80)))

    draw_targets = result.matches if result.target_texts else result.all_results
    for item in draw_targets:
        display_rectangle = tuple(
            (
                int(round(point[0] * display_scale_x)),
                int(round(point[1] * display_scale_y)),
            )
            for point in item.rectangle
        )
        draw.polygon(display_rectangle, outline=(64, 255, 64, 255), width=3)
        label = (
            f"{item.text} | 相似度={item.text_similarity:.3f}"
            if result.target_texts
            else f"{item.text} | OCR={item.ocr_score:.3f}"
        )
        left_top = display_rectangle[0]
        draw.text((left_top[0] + 4, max(0, left_top[1] - 24)), label, font=font, fill=(255, 255, 0, 255))

    lines = build_ocr_result_summary_lines(result)
    if not result.success and result.reason:
        lines.append(f"失败原因={result.reason}")

    padding = 12
    line_gap = 6
    text_heights: list[int] = []
    text_width = 0
    for line in lines:
        left, top, right, bottom = draw.textbbox((0, 0), line, font=font)
        text_width = max(text_width, right - left)
        text_heights.append(bottom - top)

    panel_width = min(image.width, text_width + padding * 2)
    panel_height = min(image.height, sum(text_heights) + line_gap * max(len(lines) - 1, 0) + padding * 2)
    panel_left = max(0, image.width - panel_width - padding)
    panel_top = padding
    panel_right = min(image.width, panel_left + panel_width)
    panel_bottom = min(image.height, panel_top + panel_height)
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


def find_strAry(
    *,
    hwnd: int | str,
    target_texts: list[str] | tuple[str, ...] | None = None,
    mode: str | None = None,
    x1: int | None = None,
    y1: int | None = None,
    x2: int | None = None,
    y2: int | None = None,
    similarity: float = 0.6,
    resize_scale: float = 1.0,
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
) -> OCRSearchResult:
    """在窗口中查找多个字符串。

    Args:
        hwnd: 目标窗口句柄。
        target_texts: 目标字符串数组；为空时返回全部 OCR 结果。
        mode: 截图模式，留空时自动回退。
        x1: 搜索区域左边界。
        y1: 搜索区域上边界。
        x2: 搜索区域右边界。
        y2: 搜索区域下边界。
        similarity: 文本相似度阈值。
        resize_scale: OCR 输入缩放比例。默认 ``1.0`` 表示原始尺寸；
            小于 ``1.0`` 通常可加快 OCR，但可能降低小字识别率。
        binary_mode: 二值化模式。默认不启用；支持 ``smart``、``otsu``、
            ``adaptive``、``fixed`` 。
        binary_threshold: 固定阈值模式使用的阈值。
        binary_block_size: 自适应阈值模式的局部窗口大小。
        binary_c: 自适应阈值模式的常量偏移。
        binary_invert: 是否反相输出二值图。
        timeout_ms: 总超时时间，单位毫秒。
        interval_ms: 重试间隔，单位毫秒。
        client_area_only: 是否只截取客户区。
        dll_path: 可选的 ds.dll 路径。
        out_result_image: 结果留证图路径。
        out_result_iamge: 兼容旧拼写的结果留证图路径。

    Returns:
        OCR 查找结果对象。
    """
    ocr_tool = RapidOCRTool()
    target_tuple = tuple(text for text in (target_texts or []) if str(text).strip())
    result_image_path = _resolve_result_image_path(out_result_iamge, out_result_image)
    started_at = time.perf_counter()
    attempts = 0
    last_reason = "ocr text not found"
    last_frame: CaptureFrame | None = None
    last_all_results: list[OCRTextMatch] = []
    last_display_bgr = None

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
        bgr = _prepare_ocr_image(
            frame=last_frame,
            resize_scale=resize_scale,
            binary_mode=binary_mode,
            binary_threshold=binary_threshold,
            binary_block_size=binary_block_size,
            binary_c=binary_c,
            binary_invert=binary_invert,
        )
        last_display_bgr = bgr
        try:
            ocr_boxes = ocr_tool.recognize(bgr)
        except Exception as exc:
            raise CaptureError(f"OCR 识别失败: {exc}") from exc
        all_results = _build_text_matches(
            frame=last_frame,
            ocr_boxes=ocr_boxes,
            target_texts=target_tuple,
            resize_scale=resize_scale,
        )
        last_all_results = all_results
        if target_tuple:
            matches = [item for item in all_results if item.text_similarity >= similarity]
            matches.sort(key=lambda item: (item.text_similarity, item.ocr_score), reverse=True)
        else:
            matches = list(all_results)

        elapsed_ms = (time.perf_counter() - started_at) * 1000
        success = bool(matches) if target_tuple else bool(all_results)
        if success:
            result = OCRSearchResult(
                success=True,
                hwnd=last_frame.hwnd,
                capture_hwnd=last_frame.capture_hwnd,
                mode=last_frame.used_mode,
                backend=last_frame.backend,
                target_texts=target_tuple,
                crop_box=last_frame.crop_box,
                width=last_frame.width,
                height=last_frame.height,
                ocr_input_width=int(bgr.shape[1]),
                ocr_input_height=int(bgr.shape[0]),
                resize_scale=float(resize_scale),
                elapsed_ms=elapsed_ms,
                attempts=attempts,
                all_results=all_results,
                matches=matches,
            )
            if result_image_path is not None:
                save_ocr_result_image(
                    frame=last_frame,
                    result=result,
                    output_path=result_image_path,
                    base_bgr_image=last_display_bgr,
                )
            return result

        if all_results:
            best_similarity = max(item.text_similarity for item in all_results)
            last_reason = f"ocr text not found, best_similarity={best_similarity:.3f}"
        else:
            last_reason = "ocr returned empty result"
        if elapsed_ms >= timeout_ms:
            break
        time.sleep(max(interval_ms, 10) / 1000.0)

    if last_frame is None:
        raise CaptureError("capture did not start")
    result = OCRSearchResult(
        success=False,
        hwnd=last_frame.hwnd,
        capture_hwnd=last_frame.capture_hwnd,
        mode=last_frame.used_mode,
        backend=last_frame.backend,
        target_texts=target_tuple,
        crop_box=last_frame.crop_box,
        width=last_frame.width,
        height=last_frame.height,
        ocr_input_width=int(last_display_bgr.shape[1]) if last_display_bgr is not None else last_frame.width,
        ocr_input_height=int(last_display_bgr.shape[0]) if last_display_bgr is not None else last_frame.height,
        resize_scale=float(resize_scale),
        elapsed_ms=(time.perf_counter() - started_at) * 1000,
        attempts=attempts,
        all_results=last_all_results,
        matches=[],
        reason=last_reason,
    )
    if result_image_path is not None:
        save_ocr_result_image(
            frame=last_frame,
            result=result,
            output_path=result_image_path,
            base_bgr_image=last_display_bgr,
        )
    return result


def find_str(
    *,
    hwnd: int | str,
    target_text: str,
    mode: str | None = None,
    x1: int | None = None,
    y1: int | None = None,
    x2: int | None = None,
    y2: int | None = None,
    similarity: float = 0.6,
    resize_scale: float = 1.0,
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
) -> OCRSearchResult:
    """在窗口中查找单个字符串，并返回最接近目标的结果。

    Args:
        hwnd: 目标窗口句柄。
        target_text: 目标字符串。
        mode: 截图模式，留空时自动回退。
        x1: 搜索区域左边界。
        y1: 搜索区域上边界。
        x2: 搜索区域右边界。
        y2: 搜索区域下边界。
        similarity: 文本相似度阈值。
        resize_scale: OCR 输入缩放比例。默认 ``1.0`` 表示原始尺寸；
            小于 ``1.0`` 通常可加快 OCR，但可能降低小字识别率。
        binary_mode: 二值化模式。默认不启用；支持 ``smart``、``otsu``、
            ``adaptive``、``fixed`` 。
        binary_threshold: 固定阈值模式使用的阈值。
        binary_block_size: 自适应阈值模式的局部窗口大小。
        binary_c: 自适应阈值模式的常量偏移。
        binary_invert: 是否反相输出二值图。
        timeout_ms: 总超时时间，单位毫秒。
        interval_ms: 重试间隔，单位毫秒。
        client_area_only: 是否只截取客户区。
        dll_path: 可选的 ds.dll 路径。
        out_result_image: 结果留证图路径。
        out_result_iamge: 兼容旧拼写的结果留证图路径。

    Returns:
        仅保留最优匹配结果的 OCR 查找结果对象。
    """
    result_image_path = _resolve_result_image_path(out_result_iamge, out_result_image)
    result = find_strAry(
        hwnd=hwnd,
        target_texts=[target_text],
        mode=mode,
        x1=x1,
        y1=y1,
        x2=x2,
        y2=y2,
        similarity=similarity,
        resize_scale=resize_scale,
        binary_mode=binary_mode,
        binary_threshold=binary_threshold,
        binary_block_size=binary_block_size,
        binary_c=binary_c,
        binary_invert=binary_invert,
        timeout_ms=timeout_ms,
        interval_ms=interval_ms,
        client_area_only=client_area_only,
        dll_path=dll_path,
        out_result_image=None,
        out_result_iamge=None,
    )
    if result.matches:
        result.matches = [result.matches[0]]
        result.success = result.matches[0].text_similarity >= similarity
        if not result.success:
            result.reason = f"ocr text not found, best_similarity={result.matches[0].text_similarity:.3f}"
    if result_image_path is not None:
        frame = capture_window(
            hwnd=hwnd,
            mode=result.mode,
            x1=x1,
            y1=y1,
            x2=x2,
            y2=y2,
            timeout_ms=max(int(timeout_ms), 100),
            client_area_only=client_area_only,
            dll_path=dll_path,
        )
        display_bgr = _prepare_ocr_image(
            frame=frame,
            resize_scale=resize_scale,
            binary_mode=binary_mode,
            binary_threshold=binary_threshold,
            binary_block_size=binary_block_size,
            binary_c=binary_c,
            binary_invert=binary_invert,
        )
        save_ocr_result_image(
            frame=frame,
            result=result,
            output_path=result_image_path,
            base_bgr_image=display_bgr,
        )
    return result
