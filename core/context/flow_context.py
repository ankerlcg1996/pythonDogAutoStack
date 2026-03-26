from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from core.context.runtime_store import ContextStore


@dataclass(slots=True)
class _ContextControl:
    """Internal runtime override requested from FlowContext."""

    result: Any
    jump: str | None
    skip_retry: bool = True


@dataclass(slots=True)
class FlowContext:
    """Shared context passed through all steps."""

    shared: ContextStore = field(default_factory=ContextStore)
    store: ContextStore = field(default_factory=ContextStore)
    history: list[dict[str, Any]] = field(default_factory=list)
    current_step: str | None = None
    _control: _ContextControl | None = field(default=None, init=False, repr=False)

    def stop(self, reason: str = "", data: dict[str, Any] | None = None):
        from core.workflow.flow_control import FLOW_JUMP_STOP, StepResult

        result = StepResult(success=True, reason=reason, data=data)
        self._control = _ContextControl(result=result, jump=FLOW_JUMP_STOP, skip_retry=True)
        return result

    def next(self, reason: str = "", data: dict[str, Any] | None = None):
        from core.workflow.flow_control import FLOW_JUMP_NEXT, StepResult

        result = StepResult(success=True, reason=reason, data=data)
        self._control = _ContextControl(result=result, jump=FLOW_JUMP_NEXT, skip_retry=True)
        return result

    def back(self, reason: str = "", data: dict[str, Any] | None = None):
        from core.workflow.flow_control import FLOW_JUMP_BACK, StepResult

        result = StepResult(success=True, reason=reason, data=data)
        self._control = _ContextControl(result=result, jump=FLOW_JUMP_BACK, skip_retry=True)
        return result

    def fail(self, reason: str = "", data: dict[str, Any] | None = None):
        from core.workflow.flow_control import StepResult

        result = StepResult(success=False, reason=reason, data=data)
        self._control = _ContextControl(result=result, jump=None, skip_retry=True)
        return result

    def route(
        self,
        name: str,
        *,
        success: bool = True,
        reason: str = "",
        data: dict[str, Any] | None = None,
    ):
        from core.workflow.flow_control import StepResult

        result = StepResult(success=success, reason=reason, data=data, route=name)
        self._control = _ContextControl(result=result, jump=None, skip_retry=True)
        return result

    def _consume_control(self) -> _ContextControl | None:
        control = self._control
        self._control = None
        return control

    def _clear_control(self) -> None:
        self._control = None
