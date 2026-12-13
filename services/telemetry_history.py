"""Bounded, thread-safe history of validated loopback telemetry observations."""
from collections import deque
from threading import Lock

from services.telemetry_transport import METRICS, TelemetryServer, validate_sample


class TelemetryHistory:
    MAX_POINTS = 60

    def __init__(self):
        self._lock = Lock()
        self._series = {}

    def append(self, sample):
        sample = validate_sample(sample)
        key = sample['client_id']
        with self._lock:
            if key not in self._series:
                if len(self._series) >= TelemetryServer.MAX_CLIENTS:
                    raise ValueError('client limit reached')
                self._series[key] = deque(maxlen=self.MAX_POINTS)
            self._series[key].append(tuple(sample[metric] for metric in METRICS))

    def series(self, client_id):
        with self._lock:
            return tuple(self._series.get(client_id, ()))
