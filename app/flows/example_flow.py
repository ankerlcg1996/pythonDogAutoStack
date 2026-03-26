from __future__ import annotations

import logging
from pathlib import Path

from app.scripts.example_script import (
    execute_script,
    finalize_script,
    initialize_script,
    prepare_script,
)
from core.context import FlowContext
from core.threading import FlowSignal, ThreadRegistry
from core.workflow import FLOW_JUMP_BACK, FLOW_JUMP_STOP, FlowBuilder

logger = logging.getLogger("app.flows.example_flow")


def build_example_flow(project_root: Path, *, signal: FlowSignal | None = None, thread_registry: ThreadRegistry | None = None):
    flow_signal = signal or FlowSignal()
    registry = thread_registry or ThreadRegistry()

    def _init_runtime(ctx: FlowContext) -> None:
        ctx.shared["project_root"] = str(project_root)
        ctx.shared["thread_registry"] = registry

    def _dispose_runtime(ctx: FlowContext, result) -> None:
        logger.info(
            "flow disposed: success=%s reason=%s",
            bool(result and result.success),
            getattr(result, "reason", ""),
        )

    return (
        FlowBuilder("automation_script")
        .signal(flow_signal)
        .init(_init_runtime)
        .dispose(_dispose_runtime)
        .step("bootstrap", initialize_script, on_fail=FLOW_JUMP_STOP, max_attempts=1, kind="script")
        .step("prepare", prepare_script, on_fail="bootstrap", max_attempts=2, retry_delay=1.0, kind="script")
        .step("execute", execute_script, on_fail=FLOW_JUMP_BACK, max_attempts=2, retry_delay=1.0, kind="script")
        .step("finalize", finalize_script, on_fail=FLOW_JUMP_STOP, max_attempts=1, kind="script")
        .build()
    )
