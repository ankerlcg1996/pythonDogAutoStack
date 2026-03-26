from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class MatchResult:
    success: bool
    score: float = 0.0
    location: tuple[int, int] | None = None
    reason: str = ""


class OpenCVMatcher:
    """Reusable OpenCV wrapper with lazy import for template matching."""

    def __init__(self) -> None:
        self._cv2 = None

    def _load_cv2(self):
        if self._cv2 is None:
            import cv2

            self._cv2 = cv2
        return self._cv2

    def match_template(self, image: Any, template: Any, threshold: float = 0.8) -> MatchResult:
        cv2 = self._load_cv2()
        result = cv2.matchTemplate(image, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        if max_val >= threshold:
            return MatchResult(success=True, score=float(max_val), location=max_loc)
        return MatchResult(success=False, score=float(max_val), reason="template match below threshold")
