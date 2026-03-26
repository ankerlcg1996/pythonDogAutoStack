from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class RetryPolicy:
    max_attempts: int = 1
    retry_delay: float = 0.0


def should_retry(attempt: int, policy: RetryPolicy, *, skip_retry: bool) -> bool:
    if skip_retry:
        return False
    return attempt < max(1, policy.max_attempts)

