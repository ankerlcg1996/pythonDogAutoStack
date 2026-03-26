from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class OCRBox:
    """单条 OCR 原始结果。"""

    text: str
    score: float
    box: list[list[float]]


class RapidOCRTool:
    """RapidOCR 工具封装，按需初始化 OCR 引擎。"""

    def __init__(self) -> None:
        """初始化 OCR 工具对象。"""
        self._engine = None

    def _load_engine(self):
        """按需加载 RapidOCR 引擎。"""
        if self._engine is None:
            try:
                from rapidocr_onnxruntime import RapidOCR
            except Exception as exc:  # pragma: no cover - runtime environment dependent
                raise RuntimeError(f"RapidOCR 引擎加载失败: {exc}") from exc

            self._engine = RapidOCR()
        return self._engine

    def recognize(self, image: Any) -> list[OCRBox]:
        """执行 OCR 识别。

        Args:
            image: 输入图像，可为 numpy 数组。

        Returns:
            统一结构化后的 OCR 结果列表。
        """
        engine = self._load_engine()
        result, _ = engine(image)
        boxes: list[OCRBox] = []
        for item in result or []:
            boxes.append(
                OCRBox(
                    text=str(item[1]),
                    score=float(item[2]),
                    box=item[0],
                )
            )
        return boxes
