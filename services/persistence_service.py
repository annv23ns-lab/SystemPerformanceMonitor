
import time

from config.settings import settings
from database.repository import MonitoringRepository


class PersistenceService:
    """Persist monitoring snapshots periodically."""

    def __init__(self, repository=None, interval=None):

        self.repository = (
            repository if repository is not None
            else MonitoringRepository()
        )

        self.interval = (
            settings.DATABASE_INTERVAL
            if interval is None
            else interval
        )

        if self.interval <= 0:
            raise ValueError(
                "Database interval must be positive"
            )

        self.next_save_time = time.monotonic()

        self.successful_writes = 0
        self.failed_writes = 0

        self.last_snapshot_id = None
        self.last_write_time_ms = 0.0
        self.total_write_time_ms = 0.0

        self.last_error = None

    def should_save(self):
        """Check whether the next write is due."""

        return time.monotonic() >= self.next_save_time

    def save_if_due(self, snapshot):
        """Save a snapshot when the interval is reached."""

        if not self.should_save():
            return None

        self.next_save_time = (
            time.monotonic() + self.interval
        )

        start_time = time.perf_counter()

        try:

            snapshot_id = self.repository.save_snapshot(
                snapshot
            )

            elapsed = (
                time.perf_counter() - start_time
            ) * 1000

            self.successful_writes += 1

            self.last_snapshot_id = snapshot_id
            self.last_write_time_ms = elapsed
            self.total_write_time_ms += elapsed

            self.last_error = None

            return snapshot_id

        except Exception as error:

            self.failed_writes += 1

            self.last_error = (
                f"{type(error).__name__}: {error}"
            )

            return None

    def get_statistics(self):
        """Return database persistence statistics."""

        average_write_time = (
            self.total_write_time_ms
            / self.successful_writes
            if self.successful_writes > 0
            else 0.0
        )

        return {
            "interval": self.interval,
            "successful_writes": self.successful_writes,
            "failed_writes": self.failed_writes,
            "last_snapshot_id": self.last_snapshot_id,
            "last_write_time_ms": self.last_write_time_ms,
            "average_write_time_ms": average_write_time,
            "last_error": self.last_error,
        }
