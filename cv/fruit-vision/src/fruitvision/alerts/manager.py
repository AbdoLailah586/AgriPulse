"""Temporal confirmation + cooldown. Knows nothing about the model."""
import logging
import time
from collections import deque
from typing import Callable

log = logging.getLogger(__name__)


def log_alert(message: str) -> None:
    log.warning("ALERT: %s", message)


class AlertManager:
    def __init__(self, threshold: float, window: int = 1, min_hits: int = 1,
                 cooldown_seconds: float = 0, sink: Callable[[str], None] = log_alert,
                 clock: Callable[[], float] = time.monotonic):
        if not 1 <= min_hits <= window:
            raise ValueError("Need 1 <= min_hits <= window")
        self.threshold, self.min_hits, self.cooldown = threshold, min_hits, cooldown_seconds
        self.sink, self.clock = sink, clock
        self.hits: deque[bool] = deque(maxlen=window)
        self.last: float | None = None

    def update(self, positive_probability: float) -> bool:
        self.hits.append(positive_probability >= self.threshold)
        now = self.clock()
        cooling = self.last is not None and now - self.last < self.cooldown
        if sum(self.hits) < self.min_hits or cooling:
            return False
        self.last = now
        self.sink(f"Visible fruit detected (p={positive_probability:.2f})")
        return True
