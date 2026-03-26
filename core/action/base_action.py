from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ActionContext:
    target: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ActionResult:
    success: bool
    reason: str = ""
    payload: dict[str, Any] | None = None


class BaseAction:
    """Base abstraction for future click/input/wait actions."""

    name = "base_action"

    def execute(self, ctx: ActionContext) -> ActionResult:
        raise NotImplementedError
