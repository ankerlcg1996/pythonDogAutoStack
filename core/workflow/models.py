from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from core.context.flow_context import FlowContext


@dataclass(slots=True)
class StepResult:
    """Result returned by every step handler."""

    success: bool
    reason: str = ""
    data: dict[str, Any] | None = None
    route: str | None = None


@dataclass(slots=True)
class GuardResult:
    """Result returned by a guard check."""

    passed: bool
    handled: bool = True
    reason: str = ""


@dataclass(slots=True)
class GuardCheck:
    """A pre-step guard that runs before step handlers."""

    name: str
    check: Callable[[FlowContext], GuardResult]
    priority: int = 0
    guard_type: str = "*"
    run_before_steps: set[str] | None = None

    @property
    def kind(self) -> str:
        return self.guard_type


@dataclass(slots=True)
class FlowStep:
    """A single runnable step with optional nested children."""

    name: str
    local_name: str
    handler: Callable[[FlowContext], StepResult]
    next_step: str
    on_success: str
    on_fail: str
    routes: dict[str, str] | None = None
    default_route: str | None = None
    max_attempts: int = 1
    retry_delay: float = 0.0
    description: str = ""
    step_type: str = "*"
    skip_guards: set[str] | None = None
    use_guards: set[str] | None = None
    init_hooks: tuple[Callable[..., Any], ...] = ()
    dispose_hooks: tuple[Callable[..., Any], ...] = ()
    guards: tuple[GuardCheck, ...] = ()
    children: tuple["FlowStep", ...] = ()

    @property
    def kind(self) -> str:
        return self.step_type


__all__ = [
    "FlowStep",
    "GuardCheck",
    "GuardResult",
    "StepResult",
]
