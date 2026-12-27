"""Provider circuit breaker state machine."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class CircuitState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class CircuitBreaker:
    failure_threshold: int
    open_duration_seconds: int
    half_open_max_calls: int
    state: CircuitState = CircuitState.CLOSED
    consecutive_failures: int = 0
    opened_at_epoch: float | None = None
    half_open_calls: int = 0

    def allow_request(self, now_epoch: float) -> bool:
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            opened_at = self.opened_at_epoch or now_epoch
            if now_epoch - opened_at >= self.open_duration_seconds:
                self.state = CircuitState.HALF_OPEN
                self.half_open_calls = 0
            else:
                return False
        if self.state == CircuitState.HALF_OPEN:
            if self.half_open_calls >= self.half_open_max_calls:
                return False
            self.half_open_calls += 1
            return True
        return True

    def record_success(self) -> None:
        self.state = CircuitState.CLOSED
        self.consecutive_failures = 0
        self.opened_at_epoch = None
        self.half_open_calls = 0

    def record_failure(self, now_epoch: float) -> None:
        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.OPEN
            self.opened_at_epoch = now_epoch
            self.half_open_calls = 0
            return
        self.consecutive_failures += 1
        if self.consecutive_failures >= self.failure_threshold:
            self.state = CircuitState.OPEN
            self.opened_at_epoch = now_epoch
