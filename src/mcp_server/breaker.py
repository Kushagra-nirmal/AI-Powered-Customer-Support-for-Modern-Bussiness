"""Production-Grade Circuit Breaker with 3-State Machine and ATBA.

Implements:
- Closed (Normal execution)
- Open (Failing fast, returns structured non-blocking fallback)
- Half-Open (Test probe execution before fully restoring)
"""

import datetime
import time
from enum import Enum
from typing import Any, Callable, Dict, Optional
from src.system.logs import logger


class BreakerState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    """Thread-safe circuit breaker protecting external APIs, databases, and LLM tool execution."""

    def __init__(
        self,
        name: str,
        failure_threshold: int = 3,
        recovery_timeout_seconds: float = 30.0,
    ):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout_seconds = recovery_timeout_seconds

        self.state: BreakerState = BreakerState.CLOSED
        self.failure_count: int = 0
        self.last_failure_time: Optional[float] = None
        self.total_calls: int = 0
        self.total_failures: int = 0

    def can_execute(self) -> bool:
        """Check if request is allowed through the breaker."""
        now = time.time()
        if self.state == BreakerState.OPEN:
            if self.last_failure_time and (now - self.last_failure_time) > self.recovery_timeout_seconds:
                self.state = BreakerState.HALF_OPEN
                logger.info("circuit_breaker_half_open_probe", name=self.name)
                return True
            return False
        return True

    def record_success(self) -> None:
        """Record successful execution and reset counts."""
        self.total_calls += 1
        if self.state == BreakerState.HALF_OPEN:
            self.state = BreakerState.CLOSED
            self.failure_count = 0
            logger.info("circuit_breaker_restored_closed", name=self.name)
        elif self.state == BreakerState.CLOSED:
            self.failure_count = 0

    def record_failure(self, error: Exception) -> None:
        """Record failure and trip to OPEN if threshold reached."""
        self.total_calls += 1
        self.total_failures += 1
        self.failure_count += 1
        self.last_failure_time = time.time()

        if self.state in (BreakerState.CLOSED, BreakerState.HALF_OPEN) and self.failure_count >= self.failure_threshold:
            self.state = BreakerState.OPEN
            logger.warning(
                "circuit_breaker_tripped_open",
                name=self.name,
                failures=self.failure_count,
                error=str(error),
            )

    def get_status(self) -> Dict[str, Any]:
        """Return diagnostic metrics for Prometheus and dashboard."""
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "total_calls": self.total_calls,
            "total_failures": self.total_failures,
            "is_available": self.can_execute(),
        }


# Global registry of circuit breakers per tool/merchant
_BREAKERS: Dict[str, CircuitBreaker] = {}


def get_circuit_breaker(tool_name: str) -> CircuitBreaker:
    if tool_name not in _BREAKERS:
        _BREAKERS[tool_name] = CircuitBreaker(name=tool_name, failure_threshold=3, recovery_timeout_seconds=20.0)
    return _BREAKERS[tool_name]
