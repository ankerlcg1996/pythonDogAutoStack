from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class MatchCandidate:
    kind: str
    success: bool
    confidence: float
    center: tuple[int, int] | None = None
    screen_center: tuple[int, int] | None = None
    detail: str = ""
    payload: dict | None = None


class MatcherTool:
    """图像、OCR 与组合识别策略层。"""

    def find_by_image(self, **kwargs) -> MatchCandidate:
        from tools.image import find_image_in_window

        result = find_image_in_window(**kwargs)
        return MatchCandidate("image", result.success, float(result.confidence), result.center, result.screen_center, result.reason, {"result": result})

    def find_by_text(self, *, target_text: str, **kwargs) -> MatchCandidate:
        from tools.ocr import find_str

        result = find_str(target_text=target_text, **kwargs)
        best_match = result.best_match
        return MatchCandidate(
            "text",
            result.success,
            float(best_match.text_similarity if best_match else 0.0),
            best_match.center if best_match else None,
            best_match.screen_center if best_match else None,
            result.reason,
            {"result": result},
        )

    def find_all_text(self, **kwargs) -> MatchCandidate:
        from tools.ocr import find_strAry

        result = find_strAry(target_texts=None, **kwargs)
        return MatchCandidate(
            "text_all",
            result.success,
            1.0 if result.success else 0.0,
            result.best_match.center if result.best_match else None,
            result.best_match.screen_center if result.best_match else None,
            result.reason,
            {"result": result},
        )

    def find_by_image_then_text(
        self,
        *,
        template_path: str | Path,
        target_text: str,
        image_kwargs: dict | None = None,
        text_kwargs: dict | None = None,
    ) -> MatchCandidate:
        image_result = self.find_by_image(template_path=template_path, **(image_kwargs or {}))
        if image_result.success:
            return image_result
        text_result = self.find_by_text(target_text=target_text, **(text_kwargs or {}))
        text_result.kind = "image_then_text"
        return text_result

    def find_by_text_then_image(
        self,
        *,
        target_text: str,
        template_path: str | Path,
        text_kwargs: dict | None = None,
        image_kwargs: dict | None = None,
    ) -> MatchCandidate:
        text_result = self.find_by_text(target_text=target_text, **(text_kwargs or {}))
        if text_result.success:
            return text_result
        image_result = self.find_by_image(template_path=template_path, **(image_kwargs or {}))
        image_result.kind = "text_then_image"
        return image_result
