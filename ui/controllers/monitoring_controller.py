import time
from copy import deepcopy

from PySide6.QtCore import QThread, Signal

from config.settings import settings
from services.monitor_service import MonitorService
from services.database_writer import DatabaseWriter


class MonitoringController(QThread):
    """Collect monitoring data and manage database persistence."""

    snapshot_ready = Signal(dict)
    status_changed = Signal(str, str)
    error_occurred = Signal(str)

    database_statistics = Signal(dict)
    database_status_changed = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.interval = float(
            settings.MONITOR_INTERVAL
        )

        self.database_interval = float(
            settings.DATABASE_INTERVAL
        )

        self.queue_capacity = 20

    def publish_database_statistics(self, writer):

        stats = writer.get_statistics()

        stats["interval"] = self.database_interval
        stats["queue_capacity"] = self.queue_capacity

        self.database_statistics.emit(stats)

        if stats.get("is_retrying"):

            self.database_status_changed.emit(
                "Retrying connection", "warning"
            )

        elif stats["last_error"]:

            self.database_status_changed.emit(
                "Write error", "error"
            )

        elif not stats["is_running"]:

            self.database_status_changed.emit(
                "Stopped", "idle"
            )

        elif stats["pending_snapshots"] >= self.queue_capacity:

            self.database_status_changed.emit(
                "Queue full", "warning"
            )

        elif stats["successful_writes"] > 0:

            self.database_status_changed.emit(
                "Saving data", "success"
            )

        else:

            self.database_status_changed.emit(
                "Waiting for first write", "info"
            )

        return stats

    def run(self):
        """Execute monitoring and persistence in background."""

        monitor = None
        writer = None

        try:

            self.status_changed.emit(
                "Initializing", "info"
            )

            monitor = MonitorService()
            monitor.start()

            # Initialize the asynchronous database writer

            self.database_status_changed.emit(
                "Initializing", "info"
            )

            try:

                writer = DatabaseWriter(
                    queue_size=self.queue_capacity
                )

                writer.start()

                self.database_status_changed.emit(
                    "Waiting for first write", "info"
                )

            except Exception as error:

                self.database_status_changed.emit(
                    "Initialization failed", "error"
                )

                self.database_statistics.emit({
                    "submitted_snapshots": 0,
                    "successful_writes": 0,
                    "failed_writes": 0,
                    "dropped_snapshots": 0,
                    "pending_snapshots": 0,
                    "last_snapshot_id": None,
                    "last_write_time_ms": 0.0,
                    "average_write_time_ms": 0.0,
                    "last_error": str(error),
                    "is_running": False,
                    "interval": self.database_interval,
                    "queue_capacity": self.queue_capacity,
                })

            next_sample = time.monotonic()
            next_write = next_sample

            while not self.isInterruptionRequested():

                snapshot = None

                # Collect system metrics

                try:

                    snapshot = monitor.get_snapshot()

                    if self.isInterruptionRequested():
                        break

                    self.snapshot_ready.emit(
                        deepcopy(snapshot)
                    )

                    self.status_changed.emit(
                        "Running", "success"
                    )

                except Exception as error:

                    self.error_occurred.emit(
                        f"{type(error).__name__}: {error}"
                    )

                    self.status_changed.emit(
                        "Collection error", "error"
                    )

                # Submit snapshots without waiting for MySQL

                if writer is not None and writer.is_running():

                    now = time.monotonic()

                    if snapshot is not None and now >= next_write:

                        try:

                            accepted = writer.submit(snapshot)

                            if not accepted:

                                self.database_status_changed.emit(
                                    "Snapshot rejected",
                                    "warning"
                                )

                        except Exception as error:

                            self.database_status_changed.emit(
                                "Submission error", "error"
                            )

                            print(
                                "[Database Submission Error]",
                                error
                            )

                        finally:

                            next_write += self.database_interval

                            while next_write <= now:

                                next_write += (
                                    self.database_interval
                                )

                    # Publish writer statistics every sample

                    self.publish_database_statistics(
                        writer
                    )

                # Maintain monitoring interval

                next_sample += self.interval

                now = time.monotonic()

                while next_sample <= now:

                    next_sample += self.interval

                while not self.isInterruptionRequested():

                    remaining = (
                        next_sample - time.monotonic()
                    )

                    if remaining <= 0:
                        break

                    self.msleep(
                        min(
                            100,
                            max(
                                1,
                                int(remaining * 1000)
                            )
                        )
                    )

        except Exception as error:

            self.error_occurred.emit(
                f"{type(error).__name__}: {error}"
            )

            self.status_changed.emit(
                "Initialization failed", "error"
            )

        finally:

            # Stop collecting new snapshots

            if monitor is not None:

                try:

                    monitor.stop()

                except Exception as error:

                    self.error_occurred.emit(
                        f"Monitoring shutdown error: {error}"
                    )

            # Flush queued snapshots before shutting down

            if writer is not None:

                self.database_status_changed.emit(
                    "Flushing queue", "warning"
                )

                try:

                    deadline = time.monotonic() + 15
                    while not writer.stop(timeout=min(1, max(0, deadline - time.monotonic()))):

                        stats = writer.get_statistics()

                        stats["interval"] = (
                            self.database_interval
                        )

                        stats["queue_capacity"] = (
                            self.queue_capacity
                        )

                        self.database_statistics.emit(
                            stats
                        )

                        self.database_status_changed.emit(
                            "Flushing queue", "warning"
                        )

                        if time.monotonic() >= deadline:
                            break

                    stats = (
                        self.publish_database_statistics(
                            writer
                        )
                    )

                    print("=" * 60)
                    print("DATABASE WRITER SHUTDOWN SUMMARY")
                    print("=" * 60)

                    print(
                        "Submitted Snapshots:",
                        stats["submitted_snapshots"]
                    )

                    print(
                        "Successful Writes:",
                        stats["successful_writes"]
                    )

                    print(
                        "Failed Writes:",
                        stats["failed_writes"]
                    )

                    print(
                        "Dropped Snapshots:",
                        stats["dropped_snapshots"]
                    )

                    print(
                        "Pending Snapshots:",
                        stats["pending_snapshots"]
                    )

                    print(
                        "Last Snapshot ID:",
                        stats["last_snapshot_id"]
                    )

                    print(
                        "Average Database Write:",
                        f'{stats["average_write_time_ms"]:.2f} ms'
                    )

                    print(
                        "Database Writer Running:",
                        stats["is_running"]
                    )

                    print("In-flight Snapshots:", stats["in_flight_snapshots"])
                    print("Retry Attempts:", stats["retry_attempts"])
                    print("Recovered Snapshots:", stats["recovered_snapshots"])
                    if stats["is_running"]:
                        print("WARNING: Shutdown deadline reached; pending/in-flight outcomes unresolved")
                        self.database_status_changed.emit("Shutdown timeout", "error")
                        self.error_occurred.emit("Database shutdown timeout; pending/in-flight outcomes unresolved")
                    print("=" * 60)

                except Exception as error:

                    self.database_status_changed.emit(
                        "Shutdown error", "error"
                    )

                    self.error_occurred.emit(
                        f"Database shutdown error: {error}"
                    )

            self.status_changed.emit(
                "Stopped", "idle"
            )

    def stop(self, timeout=10000):
        """Request interruption and wait for shutdown."""

        if not self.isRunning():
            return True

        self.requestInterruption()

        return self.wait(timeout)
