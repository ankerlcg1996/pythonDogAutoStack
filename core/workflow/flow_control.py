from __future__ import annotations

import inspect
import logging
import time
from dataclasses import dataclass
from typing import Any, Callable

from core.context.flow_context import FlowContext
from core.retry.retry_policy import RetryPolicy, should_retry
from core.threading.flow_signal import FlowSignal
from core.workflow.constants import (
    FLOW_JUMP_BACK,
    FLOW_JUMP_NEXT,
    FLOW_JUMP_SELF,
    FLOW_JUMP_STOP,
)
from core.workflow.models import FlowStep, GuardCheck, GuardResult, StepResult

logger = logging.getLogger("workflow.flow_control")

FlowHook = Callable[..., Any]


@dataclass(slots=True)
class _ScopeExit:
    """Internal scope-exit signal used by the recursive runner."""

    result: StepResult
    stop_flow: bool = False

class FlowBuilder:
    """Builder for a flow scope."""

    def __init__(self, name: str = "") -> None:
        self.name = name
        self._steps: list[FlowStepBuilder] = []
        self._guards: list[GuardCheck] = []
        self._init_hooks: list[FlowHook] = []
        self._dispose_hooks: list[FlowHook] = []
        self._signal: FlowSignal | None = None

    def signal(self, sig: FlowSignal | None = None) -> "FlowBuilder":
        self._signal = sig if sig is not None else FlowSignal()
        return self

    def init(self, action: FlowHook) -> "FlowBuilder":
        self._init_hooks.append(action)
        return self

    def dispose(self, action: FlowHook) -> "FlowBuilder":
        self._dispose_hooks.append(action)
        return self

    def guard(
        self,
        name: str,
        check: Callable[[FlowContext], GuardResult],
        *,
        priority: int = 0,
        kind: str | None = None,
        guard_type: str | None = None,
        run_before_steps: set[str] | None = None,
    ) -> "FlowBuilder":
        guard_kind = _pick_kind(kind=kind, legacy=guard_type, field_name="guard")
        self._guards.append(
            GuardCheck(
                name=name,
                check=check,
                priority=priority,
                guard_type=guard_kind,
                run_before_steps=run_before_steps,
            )
        )
        return self

    def step(
        self,
        name: str,
        handler: Callable[[FlowContext], StepResult],
        *,
        on_success: str = FLOW_JUMP_NEXT,
        on_fail: str = FLOW_JUMP_BACK,
        routes: dict[str, str] | None = None,
        default: str | None = None,
        max_attempts: int = 1,
        retry_delay: float = 0,
        desc: str = "",
        kind: str | None = None,
        step_type: str | None = None,
        skip_guards: set[str] | None = None,
        use_guards: set[str] | None = None,
        sub_flow: "FlowBuilder | None" = None,
        FlowBuilder: "FlowBuilder | None" = None,
        build: Callable[["FlowStepBuilder"], Any] | None = None,
    ) -> "FlowBuilder":
        child = self.add_step(
            name,
            handler,
            on_success=on_success,
            on_fail=on_fail,
            routes=routes,
            default=default,
            max_attempts=max_attempts,
            retry_delay=retry_delay,
            desc=desc,
            kind=kind,
            step_type=step_type,
            skip_guards=skip_guards,
            use_guards=use_guards,
            sub_flow=sub_flow,
            FlowBuilder=FlowBuilder,
        )
        if build is not None:
            build(child)
        return self

    def add_step(
        self,
        name: str,
        handler: Callable[[FlowContext], StepResult],
        *,
        on_success: str = FLOW_JUMP_NEXT,
        on_fail: str = FLOW_JUMP_BACK,
        routes: dict[str, str] | None = None,
        default: str | None = None,
        max_attempts: int = 1,
        retry_delay: float = 0,
        desc: str = "",
        kind: str | None = None,
        step_type: str | None = None,
        skip_guards: set[str] | None = None,
        use_guards: set[str] | None = None,
        sub_flow: "FlowBuilder | None" = None,
        FlowBuilder: "FlowBuilder | None" = None,
    ) -> "FlowStepBuilder":
        step_kind = _pick_kind(kind=kind, legacy=step_type, field_name="step")
        nested_flow = _pick_nested_flow(sub_flow=sub_flow, flow_builder=FlowBuilder)
        child = FlowStepBuilder(
            parent=self,
            name=name,
            handler=handler,
            on_success=on_success,
            on_fail=on_fail,
            routes=routes,
            default=default,
            max_attempts=max_attempts,
            retry_delay=retry_delay,
            desc=desc,
            kind=step_kind,
            skip_guards=skip_guards,
            use_guards=use_guards,
        )
        if nested_flow is not None:
            child.attach_subflow(nested_flow)
        self._steps.append(child)
        return child

    def build(self) -> "FlowRunner":
        steps = self._compile_scope(parent_path="")
        if not steps:
            raise ValueError("no steps defined")
        return FlowRunner(
            steps,
            guards=self._guards,
            init_hooks=tuple(self._init_hooks),
            dispose_hooks=tuple(self._dispose_hooks),
            signal=self._signal,
            name=self.name,
        )

    def _compile_scope(self, parent_path: str) -> list[FlowStep]:
        if not self._steps:
            return []

        local_names = [step.local_name for step in self._steps]
        if len(set(local_names)) != len(local_names):
            raise ValueError("duplicate step names")

        full_names = {
            step.local_name: _join_step_name(parent_path, step.local_name)
            for step in self._steps
        }

        compiled: list[FlowStep] = []
        for index, step_builder in enumerate(self._steps):
            current_name = full_names[step_builder.local_name]
            next_name = (
                full_names[self._steps[index + 1].local_name]
                if index + 1 < len(self._steps)
                else (FLOW_JUMP_BACK if parent_path else FLOW_JUMP_STOP)
            )
            on_success = _resolve_target(
                target=step_builder.on_success,
                fallback_next=next_name,
                current_step=current_name,
                target_map=full_names,
                parent_path=parent_path,
            )
            on_fail = _resolve_target(
                target=step_builder.on_fail,
                fallback_next=next_name,
                current_step=current_name,
                target_map=full_names,
                parent_path=parent_path,
            )
            routes = None
            if step_builder.routes:
                routes = {
                    route_name: _resolve_target(
                        target=route_target,
                        fallback_next=next_name,
                        current_step=current_name,
                        target_map=full_names,
                        parent_path=parent_path,
                    )
                    for route_name, route_target in step_builder.routes.items()
                }
            default_route = None
            if step_builder.default_route is not None:
                default_route = _resolve_target(
                    target=step_builder.default_route,
                    fallback_next=next_name,
                    current_step=current_name,
                    target_map=full_names,
                    parent_path=parent_path,
                )
            compiled.append(
                FlowStep(
                    name=current_name,
                    local_name=step_builder.local_name,
                    handler=step_builder.handler,
                    next_step=next_name,
                    on_success=on_success,
                    on_fail=on_fail,
                    routes=routes,
                    default_route=default_route,
                    max_attempts=step_builder.max_attempts,
                    retry_delay=step_builder.retry_delay,
                    description=step_builder.description,
                    step_type=step_builder.step_type,
                    skip_guards=step_builder.skip_guards,
                    use_guards=step_builder.use_guards,
                    init_hooks=tuple(step_builder._init_hooks),
                    dispose_hooks=tuple(step_builder._dispose_hooks),
                    guards=tuple(step_builder._guards),
                    children=tuple(step_builder._compile_scope(current_name)),
                )
            )
        return compiled


class FlowStepBuilder(FlowBuilder):
    """A step definition that also acts as a nested FlowBuilder scope."""

    def __init__(
        self,
        *,
        parent: FlowBuilder,
        name: str,
        handler: Callable[[FlowContext], StepResult],
        on_success: str,
        on_fail: str,
        routes: dict[str, str] | None,
        default: str | None,
        max_attempts: int,
        retry_delay: float,
        desc: str,
        kind: str,
        skip_guards: set[str] | None,
        use_guards: set[str] | None,
    ) -> None:
        super().__init__(name=name)
        self._parent = parent
        self.local_name = name
        self.handler = handler
        self.on_success = on_success
        self.on_fail = on_fail
        self.routes = routes
        self.default_route = default
        self.max_attempts = max_attempts
        self.retry_delay = retry_delay
        self.description = desc
        self.step_type = kind
        self.skip_guards = skip_guards
        self.use_guards = use_guards

    def end(self) -> FlowBuilder:
        return self._parent

    def attach_subflow(self, sub_flow: FlowBuilder) -> "FlowStepBuilder":
        self._guards.extend(sub_flow._guards)
        self._init_hooks.extend(sub_flow._init_hooks)
        self._dispose_hooks.extend(sub_flow._dispose_hooks)
        for step in sub_flow._steps:
            step._parent = self
            self._steps.append(step)
        return self


class FlowRunner:
    """Execute steps according to declared transitions."""

    def __init__(
        self,
        steps: list[FlowStep],
        *,
        guards: list[GuardCheck] | None = None,
        init_hooks: tuple[FlowHook, ...] = (),
        dispose_hooks: tuple[FlowHook, ...] = (),
        signal: FlowSignal | None = None,
        name: str = "",
        max_visits_per_step: int = 5,
        logger_: logging.Logger | None = None,
    ) -> None:
        if not steps:
            raise ValueError("steps must not be empty")
        self.name = name
        self._steps = steps
        self._guards = sorted(guards or [], key=lambda guard: guard.priority, reverse=True)
        self._init_hooks = tuple(init_hooks)
        self._dispose_hooks = tuple(dispose_hooks)
        self._signal = signal
        self._logger = logger_ or logger
        self.max_visits_per_step = max_visits_per_step
        self._by_name = {step.name: step for step in steps}
        if len(self._by_name) != len(steps):
            raise ValueError("duplicate flow step names")

    @property
    def signal(self) -> FlowSignal | None:
        return self._signal

    def _run_guards(
        self,
        ctx: FlowContext,
        step: FlowStep,
        active_guards: list[GuardCheck],
    ) -> StepResult | None:
        skip = step.skip_guards or set()
        forced = step.use_guards or set()
        executed: set[str] = set()

        for guard in active_guards:
            if guard.name in skip:
                continue
            if guard.name in executed:
                continue
            if guard.run_before_steps is not None and step.name not in guard.run_before_steps and step.local_name not in guard.run_before_steps:
                continue
            type_matches = guard.guard_type == "*" or step.step_type == "*" or guard.guard_type == step.step_type
            if not type_matches and guard.name not in forced:
                continue
            executed.add(guard.name)
            try:
                result = guard.check(ctx)
            except Exception as exc:
                self._logger.warning("guard '%s' raised: %s", guard.name, exc)
                continue
            if result.passed:
                continue
            if result.handled:
                self._logger.info("guard '%s' detected and resolved issue: %s", guard.name, result.reason)
                continue
            self._logger.error("guard '%s' blocked step '%s': %s", guard.name, step.name, result.reason)
            return StepResult(success=False, reason=f"guard:{guard.name}: {result.reason}")
        return None

    def _run_scope_hooks(
        self,
        hooks: tuple[FlowHook, ...],
        ctx: FlowContext,
        phase: str,
        result: StepResult | None = None,
    ) -> StepResult | None:
        for hook in hooks:
            try:
                params = inspect.signature(hook).parameters
                if len(params) >= 2:
                    hook(ctx, result)
                else:
                    hook(ctx)
            except Exception as exc:
                return StepResult(success=False, reason=f"{phase} hook failed: {exc}")
        return None

    def _finalize_scope_exit(
        self,
        scope_exit: _ScopeExit,
        ctx: FlowContext,
        dispose_hooks: tuple[FlowHook, ...],
    ) -> _ScopeExit:
        hook_error = self._run_scope_hooks(dispose_hooks, ctx, phase="dispose", result=scope_exit.result)
        if hook_error is not None:
            return _ScopeExit(result=hook_error, stop_flow=True)
        return scope_exit

    def _run_scope(
        self,
        steps: list[FlowStep],
        ctx: FlowContext,
        inherited_guards: list[GuardCheck],
        *,
        is_root: bool,
        init_hooks: tuple[FlowHook, ...],
        dispose_hooks: tuple[FlowHook, ...],
    ) -> _ScopeExit:
        init_error = self._run_scope_hooks(init_hooks, ctx, phase="init")
        if init_error is not None:
            return self._finalize_scope_exit(_ScopeExit(result=init_error, stop_flow=True), ctx, dispose_hooks)

        current = steps[0]
        by_name = {step.name: step for step in steps}
        attempt_counts: dict[str, int] = {}
        visit_counts: dict[str, int] = {}
        step_index = 0

        while current:
            if self._signal and not self._signal._wait_if_paused(current.name):
                return self._finalize_scope_exit(
                    _ScopeExit(result=StepResult(success=False, reason="stopped by signal"), stop_flow=True),
                    ctx,
                    dispose_hooks,
                )

            visit_counts[current.name] = visit_counts.get(current.name, 0) + 1
            if visit_counts[current.name] > self.max_visits_per_step:
                reason = f"step '{current.name}' exceeded max visits ({self.max_visits_per_step})"
                return self._finalize_scope_exit(_ScopeExit(result=StepResult(success=False, reason=reason), stop_flow=True), ctx, dispose_hooks)

            ctx.current_step = current.name
            ctx._clear_control()
            attempt = attempt_counts.get(current.name, 0) + 1
            attempt_counts[current.name] = attempt
            step_index += 1

            t0 = time.monotonic()
            self._logger.info(">>> [%d] %s (%d/%d)", step_index, current.name, attempt, current.max_attempts)

            active_guards = sorted([*inherited_guards, *current.guards], key=lambda g: g.priority, reverse=True)
            guard_block = self._run_guards(ctx, current, active_guards)
            if guard_block is not None:
                result = guard_block
            else:
                try:
                    result = current.handler(ctx)
                except Exception as exc:
                    result = StepResult(success=False, reason=str(exc))

            control = ctx._consume_control()
            skip_retry = False
            forced_jump: str | None = None
            if control is not None:
                result = control.result
                skip_retry = control.skip_retry
                forced_jump = control.jump

            if result.data:
                ctx.store.update(result.data)
                ctx.shared.update(result.data)

            if control is None and result.success and current.children:
                child_forced_stop = False
                child_exit = self._run_scope(
                    list(current.children),
                    ctx,
                    active_guards,
                    is_root=False,
                    init_hooks=current.init_hooks,
                    dispose_hooks=current.dispose_hooks,
                )
                if child_exit.stop_flow:
                    if child_exit.result.success:
                        child_result = child_exit.result
                    else:
                        child_result = StepResult(
                            success=False,
                            reason=f"child flow failed under '{current.name}': {child_exit.result.reason}",
                        )
                    result = child_result
                    child_forced_stop = True
                else:
                    result = child_exit.result
                    child_forced_stop = False
            else:
                child_forced_stop = False

            elapsed = time.monotonic() - t0
            ctx.history.append({
                "step": current.name,
                "success": result.success,
                "reason": result.reason,
                "elapsed": round(elapsed, 3),
            })

            if result.success:
                self._logger.info("<<< %s: SUCCESS (%.1fs)", current.name, elapsed)
                attempt_counts[current.name] = 0
            else:
                self._logger.info("<<< %s: FAILED (%.1fs)", current.name, elapsed)

            route_target: str | None = None
            if result.route is not None:
                route_target = (current.routes or {}).get(result.route, current.default_route)
                skip_retry = True

            if route_target is not None:
                next_name = route_target
            elif child_forced_stop:
                next_name = FLOW_JUMP_STOP
            elif forced_jump is not None:
                if forced_jump == FLOW_JUMP_NEXT:
                    next_name = current.next_step
                elif forced_jump == FLOW_JUMP_SELF:
                    next_name = current.name
                else:
                    next_name = forced_jump
            else:
                retry_policy = RetryPolicy(
                    max_attempts=current.max_attempts,
                    retry_delay=current.retry_delay,
                )
                if not result.success and should_retry(
                    attempt_counts[current.name],
                    retry_policy,
                    skip_retry=skip_retry,
                ):
                    if retry_policy.retry_delay > 0:
                        time.sleep(retry_policy.retry_delay)
                    next_name = current.name
                else:
                    if not result.success:
                        attempt_counts[current.name] = 0
                    next_name = current.on_success if result.success else current.on_fail
                    if not result.success and next_name != FLOW_JUMP_STOP:
                        self._logger.info("    -> jump to %s", next_name)

            if next_name == FLOW_JUMP_STOP:
                return self._finalize_scope_exit(_ScopeExit(result=result, stop_flow=True), ctx, dispose_hooks)
            if next_name == FLOW_JUMP_BACK:
                return self._finalize_scope_exit(_ScopeExit(result=result, stop_flow=False), ctx, dispose_hooks)
            if next_name == FLOW_JUMP_SELF:
                next_name = current.name

            current = by_name.get(next_name)
            if current is None:
                raise KeyError(f"unknown step: {next_name}")

        return self._finalize_scope_exit(_ScopeExit(result=StepResult(success=False, reason="flow ended unexpectedly"), stop_flow=True), ctx, dispose_hooks)

    def run(self, ctx: FlowContext | None = None) -> StepResult:
        if ctx is None:
            ctx = FlowContext()
        scope_exit = self._run_scope(
            self._steps,
            ctx,
            inherited_guards=list(self._guards),
            is_root=True,
            init_hooks=self._init_hooks,
            dispose_hooks=self._dispose_hooks,
        )
        return scope_exit.result


def _join_step_name(parent_path: str, step_name: str) -> str:
    if not parent_path:
        return step_name
    return f"{parent_path}.{step_name}"


def _resolve_target(
    *,
    target: str,
    fallback_next: str,
    current_step: str,
    target_map: dict[str, str],
    parent_path: str,
) -> str:
    if target in {"next", FLOW_JUMP_NEXT}:
        return fallback_next
    if target in {"self", FLOW_JUMP_SELF}:
        return current_step
    if target in {"stop", FLOW_JUMP_STOP}:
        return FLOW_JUMP_STOP
    if target in {"back", FLOW_JUMP_BACK}:
        return FLOW_JUMP_BACK if parent_path else FLOW_JUMP_STOP
    resolved = target_map.get(target)
    if resolved is None:
        raise ValueError(f"unknown transition target: {target}")
    return resolved


def _pick_nested_flow(*, sub_flow: FlowBuilder | None, flow_builder: FlowBuilder | None) -> FlowBuilder | None:
    if sub_flow is not None and flow_builder is not None:
        raise ValueError("use either 'sub_flow' or 'FlowBuilder', not both")
    return sub_flow if sub_flow is not None else flow_builder


def _pick_kind(*, kind: str | None, legacy: str | None, field_name: str) -> str:
    if kind is not None and legacy is not None and kind != legacy:
        raise ValueError(f"conflicting {field_name} kind values")
    return kind or legacy or "*"
