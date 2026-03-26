from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Generic, TypeVar

from core.retry.retry_policy import RetryPolicy

T = TypeVar("T")


@dataclass(slots=True)
class RetryState:
    attempt: int
    is_last_attempt: bool


class RetryExecutor(Generic[T]):
    """Generic retry executor for framework-level tasks."""

    def __init__(self, policy: RetryPolicy) -> None:
        self.policy = policy

    def run(self, action: Callable[[RetryState], T], should_accept: Callable[[T], bool]) -> T:
        last_result: T | None = None
        max_attempts = max(1, self.policy.max_attempts)
        for attempt in range(1, max_attempts + 1):
            state = RetryState(attempt=attempt, is_last_attempt=attempt >= max_attempts)
            result = action(state)
            last_result = result
            if should_accept(result):
                return result
            if not state.is_last_attempt and self.policy.retry_delay > 0:
                time.sleep(self.policy.retry_delay)
        assert last_result is not None
        return last_result


__all__ = ["RetryExecutor", "RetryState"]
