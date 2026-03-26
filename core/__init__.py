"""Core framework package for reusable automation runtime building blocks."""

from core.context import ContextStore, FlowContext
from core.retry import RetryExecutor, RetryPolicy, RetryState, should_retry
from core.threading import FlowSignal, ManagedThread, ThreadRegistry
from core.workflow import (
    FLOW_JUMP_BACK,
    FLOW_JUMP_NEXT,
    FLOW_JUMP_SELF,
    FLOW_JUMP_STOP,
    FlowBuilder,
    FlowRunner,
    FlowStep,
    FlowStepBuilder,
    GuardCheck,
    GuardResult,
    StepResult,
)

__all__ = [
    "ContextStore",
    "FLOW_JUMP_BACK",
    "FLOW_JUMP_NEXT",
    "FLOW_JUMP_SELF",
    "FLOW_JUMP_STOP",
    "FlowBuilder",
    "FlowContext",
    "FlowRunner",
    "FlowSignal",
    "FlowStep",
    "FlowStepBuilder",
    "GuardCheck",
    "GuardResult",
    "ManagedThread",
    "RetryExecutor",
    "RetryPolicy",
    "RetryState",
    "StepResult",
    "ThreadRegistry",
    "should_retry",
]
