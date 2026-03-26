from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class AssertionContext:
    subject: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AssertionResult:
    passed: bool
    reason: str = ""
    payload: dict[str, Any] | None = None


class BaseAssertion:
    """Base abstraction for future OCR/template/status assertions."""

    name = "base_assertion"

    def check(self, ctx: AssertionContext) -> AssertionResult:
        raise NotImplementedError
