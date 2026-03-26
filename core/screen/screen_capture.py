from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ScreenCaptureRequest:
    region: tuple[int, int, int, int] | None = None
    hwnd: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ScreenCaptureFrame:
    width: int
    height: int
    source: str = ""
    payload: Any = None


@dataclass(slots=True)
class ScreenCaptureResult:
    success: bool
    reason: str = ""
    frame: ScreenCaptureFrame | None = None
