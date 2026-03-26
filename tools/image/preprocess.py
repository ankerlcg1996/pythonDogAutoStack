from __future__ import annotations

"""图像预处理工具，提供可选的二值化能力。"""

from typing import Literal

from tools.image.capture import CaptureError

BinaryMode = Literal["smart", "otsu", "adaptive", "fixed"]


def normalize_binary_mode(binary_mode: str | None) -> BinaryMode | None:
    """标准化二值化模式名称。

    Args:
        binary_mode: 用户传入的二值化模式。支持 ``None``、``smart``、``otsu``、
            ``adaptive``、``fixed`` 及其常见别名。

    Returns:
        标准化后的二值化模式；未启用时返回 ``None`` 。
    """
    if binary_mode is None:
        return None
    normalized = str(binary_mode).strip().lower()
    if not normalized or normalized in {"none", "off", "false", "disable", "disabled"}:
        return None
    aliases: dict[str, BinaryMode] = {
        "smart": "smart",
        "auto": "smart",
        "adaptive": "adaptive",
        "adaptive_threshold": "adaptive",
        "otsu": "otsu",
        "fixed": "fixed",
        "threshold": "fixed",
        "manual": "fixed",
    }
    if normalized not in aliases:
        raise CaptureError(f"unsupported binary mode: {binary_mode}")
    return aliases[normalized]


def _normalize_binary_params(
    *,
    binary_threshold: int,
    binary_block_size: int,
    binary_c: int,
) -> tuple[int, int, int]:
    """标准化二值化参数。

    Args:
        binary_threshold: 固定阈值模式使用的阈值，范围 ``0~255`` 。
        binary_block_size: 自适应阈值使用的局部窗口大小，必须为奇数。
        binary_c: 自适应阈值使用的常量偏移。

    Returns:
        归一化后的 ``(threshold, block_size, c)`` 参数元组。
    """
    threshold = max(0, min(255, int(binary_threshold)))
    block_size = max(3, int(binary_block_size))
    if block_size % 2 == 0:
        block_size += 1
    return threshold, block_size, int(binary_c)


def _pick_smart_binary_mode(gray_image, cv2) -> BinaryMode:
    """根据图像对比度与光照情况选择更合适的二值化策略。

    Args:
        gray_image: 灰度图像。
        cv2: OpenCV 模块对象。

    Returns:
        智能模式最终选择的具体二值化模式。
    """
    contrast_std = float(gray_image.std())
    dynamic_range = int(gray_image.max()) - int(gray_image.min())
    blurred = cv2.GaussianBlur(gray_image, (5, 5), 0)
    lighting_delta = float(cv2.absdiff(gray_image, blurred).mean())
    if contrast_std < 35 or dynamic_range < 110 or lighting_delta > 18:
        return "adaptive"
    return "otsu"


def apply_binary_to_bgr(
    image,
    *,
    binary_mode: str | None = None,
    binary_threshold: int = 127,
    binary_block_size: int = 31,
    binary_c: int = 11,
    binary_invert: bool = False,
):
    """对 BGR 图像执行可选二值化，并保持返回 BGR 三通道图像。

    Args:
        image: 原始 BGR 图像数组。
        binary_mode: 二值化模式。留空时不处理；支持 ``smart``、``otsu``、
            ``adaptive``、``fixed`` 。
        binary_threshold: 固定阈值模式使用的阈值。
        binary_block_size: 自适应阈值模式的局部窗口大小。
        binary_c: 自适应阈值模式的常量偏移。
        binary_invert: 是否反相输出黑白结果。

    Returns:
        处理后的 BGR 图像数组；未启用二值化时直接返回原图。
    """
    mode = normalize_binary_mode(binary_mode)
    if mode is None:
        return image

    import cv2

    threshold, block_size, adaptive_c = _normalize_binary_params(
        binary_threshold=binary_threshold,
        binary_block_size=binary_block_size,
        binary_c=binary_c,
    )
    gray_image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if mode == "smart":
        mode = _pick_smart_binary_mode(gray_image, cv2)

    threshold_flag = cv2.THRESH_BINARY_INV if binary_invert else cv2.THRESH_BINARY
    if mode == "otsu":
        _, binary_image = cv2.threshold(gray_image, 0, 255, threshold_flag | cv2.THRESH_OTSU)
    elif mode == "adaptive":
        binary_image = cv2.adaptiveThreshold(
            gray_image,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            threshold_flag,
            block_size,
            adaptive_c,
        )
    elif mode == "fixed":
        _, binary_image = cv2.threshold(gray_image, threshold, 255, threshold_flag)
    else:
        raise CaptureError(f"unsupported binary mode: {mode}")
    return cv2.cvtColor(binary_image, cv2.COLOR_GRAY2BGR)
