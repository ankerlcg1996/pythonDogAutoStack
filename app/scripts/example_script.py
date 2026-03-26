from __future__ import annotations

from core.context import FlowContext
from core.workflow.models import StepResult


def initialize_script(ctx: FlowContext) -> StepResult:
    ctx.shared.setdefault("script_name", "example")
    ctx.shared.setdefault("attempt", 1)
    return StepResult(success=True, reason="script initialized")


def prepare_script(ctx: FlowContext) -> StepResult:
    script_name = str(ctx.shared.get("script_name", "example"))
    return StepResult(success=True, reason=f"{script_name} prepared")


def execute_script(ctx: FlowContext) -> StepResult:
    execution_count = int(ctx.shared.get("execution_count", 0)) + 1
    return StepResult(
        success=True,
        reason="script executed",
        data={"execution_count": execution_count},
    )


def finalize_script(ctx: FlowContext) -> StepResult:
    return StepResult(success=True, reason="script finished")
