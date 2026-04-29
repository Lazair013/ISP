import logging
import time

from django.core.cache import cache

logger = logging.getLogger(__name__)


class CircuitBreakerOpen(Exception):
    pass


class CircuitBreaker:
    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
    ):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout

    @property
    def _failures_key(self) -> str:
        return f'cb:{self.name}:failures'

    @property
    def _open_until_key(self) -> str:
        return f'cb:{self.name}:open_until'

    def is_open(self) -> bool:
        return bool(cache.get(self._open_until_key))

    def status(self) -> str:
        return 'open' if self.is_open() else 'closed'

    def record_success(self) -> None:
        cache.delete(self._failures_key)
        cache.delete(self._open_until_key)

    def record_failure(self) -> int:
        cache.add(self._failures_key, 0, self.recovery_timeout)
        try:
            failures = cache.incr(self._failures_key)
        except Exception:
            failures = 1

        if failures >= self.failure_threshold:
            cache.set(
                self._open_until_key,
                time.time() + self.recovery_timeout,
                self.recovery_timeout + 10,
            )
            logger.warning(
                'Circuit breaker [%s] OPENED after %d consecutive failures (will retry in %ds)',
                self.name, failures, self.recovery_timeout,
            )

        return failures
