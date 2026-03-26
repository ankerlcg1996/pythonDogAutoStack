from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class AirCVMatchResult:
    success: bool
    confidence: float = 0.0
    rectangle: tuple[int, int, int, int] | None = None
    reason: str = ""


class AirCVMatcher:
    """Reusable aircv wrapper for higher-level image search."""

    def __init__(self) -> None:
        self._aircv = None

    def _load_aircv(self):
        if self._aircv is None:
            import aircv as aircv

            self._aircv = aircv
        return self._aircv

    def find_template(self, source: Any, search: Any) -> AirCVMatchResult:
        aircv = self._load_aircv()
        result = aircv.find_template(source, search)
        if not result:
            return AirCVMatchResult(success=False, reason="aircv could not locate template")
        rectangle = result.get("rectangle")
        confidence = float(result.get("confidence", 0.0))
        return AirCVMatchResult(success=True, confidence=confidence, rectangle=rectangle)
