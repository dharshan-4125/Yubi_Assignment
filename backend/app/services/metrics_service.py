"""Thread-safe runtime metrics collector for latency, throughput, and cache stats."""

from collections import deque
import threading
import time
from typing import Any, Deque, Dict
import numpy as np

from app.pricing.schedule import SCHEDULE_CACHE


class MetricsCollector:
    """Bounded sliding-window metrics collector."""

    def __init__(self, window_size: int = 5000) -> None:
        self._lock = threading.Lock()
        self._latencies_ms: Deque[float] = deque(maxlen=window_size)
        self._started_at = time.time()
        self.bonds_priced = 0
        self.pricing_errors = 0
        self.last_batch_throughput_bps = 0.0

    def record_pricing(self, latency_ms: float, count: int = 1, errors: int = 0) -> None:
        with self._lock:
            self._latencies_ms.append(latency_ms)
            self.bonds_priced += count
            self.pricing_errors += errors

    def record_batch_throughput(self, throughput_bps: float) -> None:
        with self._lock:
            self.last_batch_throughput_bps = throughput_bps

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            arr = np.array(self._latencies_ms, dtype=np.float64) if self._latencies_ms else np.array([0.0])
            uptime = max(time.time() - self._started_at, 1e-6)
            return {
                "uptime_seconds": round(uptime, 2),
                "bonds_priced": self.bonds_priced,
                "pricing_errors": self.pricing_errors,
                "avg_latency_ms": round(float(np.mean(arr)), 4),
                "p50_latency_ms": round(float(np.percentile(arr, 50)), 4),
                "p95_latency_ms": round(float(np.percentile(arr, 95)), 4),
                "p99_latency_ms": round(float(np.percentile(arr, 99)), 4),
                "throughput_bonds_per_sec": round(self.bonds_priced / uptime, 2),
                "last_batch_throughput_bps": round(self.last_batch_throughput_bps, 2),
                "schedule_cache": SCHEDULE_CACHE.stats(),
            }


METRICS = MetricsCollector()
