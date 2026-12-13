import time
from copy import deepcopy

from PySide6.QtCore import QThread, Signal

from config.settings import settings
from config.app_logging import LOGGER, log_counters
from services.monitor_service import MonitorService
from services.database_writer import DatabaseWriter
from services.alert_runtime import AlertRuntime


class MonitoringController(QThread):
    """Collect monitoring data and manage database persistence."""

    snapshot_ready = Signal(dict)
    status_changed = Signal(str, str)
    error_occurred = Signal(str)

    database_statistics = Signal(dict)
    database_status_changed = Signal(str, str)

    alert_statistics = Signal(dict)
    alert_events_ready = Signal(object)
    active_alerts_ready = Signal(object)
    alert_error = Signal(str)

    def __init__(self, parent=None, *, alert_rules=None):
        super().__init__(parent)

        self.interval = float(
            settings.MONITOR_INTERVAL
        )

        self.database_interval = float(
            settings.DATABASE_INTERVAL
        )

        self.queue_capacity = 20
        self.alert_rules = None if alert_rules is None else dict(alert_rules)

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
        alerts = None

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

                LOGGER.warning("Database initialization failed")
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

            try:
                alerts = AlertRuntime(monitor.get_system_info(), rules=self.alert_rules)
                alerts.start()
            except Exception as error:
                self.alert_error.emit(f"Alert initialization error: {error}")
                LOGGER.warning("Alert initialization error")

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

                # Evaluate every fresh sample; persistence runs independently.
                if alerts is not None and snapshot is not None:
                    try:
                        events = alerts.observe(snapshot)
                        if events:
                            self.alert_events_ready.emit(events)
                        self.active_alerts_ready.emit(alerts.active_alerts())
                        self.alert_statistics.emit(alerts.get_statistics())
                    except Exception as error:
                        self.alert_error.emit(f"Alert evaluation error: {error}")
                        LOGGER.warning("Alert evaluation error")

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

                            LOGGER.warning("Database submission error")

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

            # Start alert drain before snapshot drain, so deadlines overlap.
            alert_deadline = time.monotonic() + 15
            if alerts is not None:
                alerts.request_stop()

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

                    log_counters("DATABASE WRITER SHUTDOWN SUMMARY", stats, (
                        ("Submitted Snapshots", "submitted_snapshots"),
                        ("Successful Writes", "successful_writes"),
                        ("Failed Writes", "failed_writes"),
                        ("Dropped Snapshots", "dropped_snapshots"),
                        ("Pending Snapshots", "pending_snapshots"),
                        ("Last Snapshot ID", "last_snapshot_id"),
                        ("Average Database Write (ms)", "average_write_time_ms"),
                        ("Database Writer Running", "is_running"),
                        ("In-flight Snapshots", "in_flight_snapshots"),
                        ("Retry Attempts", "retry_attempts"),
                        ("Recovered Snapshots", "recovered_snapshots"),
                    ))
                    if stats["is_running"]:
                        LOGGER.warning("Shutdown deadline reached; pending/in-flight outcomes unresolved")
                        self.database_status_changed.emit("Shutdown timeout", "error")
                        self.error_occurred.emit("Database shutdown timeout; pending/in-flight outcomes unresolved")

                except Exception as error:

                    LOGGER.error("Database shutdown error")
                    self.database_status_changed.emit(
                        "Shutdown error", "error"
                    )

                    self.error_occurred.emit(
                        f"Database shutdown error: {error}"
                    )

            if alerts is not None:
                try:
                    stopped = alerts.stop(timeout=max(0, alert_deadline - time.monotonic()))
                    stats = alerts.get_statistics()
                    self.alert_statistics.emit(stats)
                    log_counters("ALERT WRITER SHUTDOWN SUMMARY", stats, (
                        ("Submitted Events", "submitted_events"),
                        ("Successful Writes", "successful_writes"),
                        ("Failed Writes", "failed_writes"),
                        ("Dropped Events", "dropped_events"),
                        ("Pending Events", "pending_events"),
                        ("In-flight Events", "in_flight_events"),
                        ("Retry Attempts", "retry_attempts"),
                        ("Registration Retries", "registration_retries"),
                        ("Recovered Events", "recovered_events"),
                        ("Skipped Snapshots", "skipped_snapshots"),
                        ("Evaluation Errors", "evaluation_errors"),
                        ("Active Alerts", "active_alerts"),
                        ("Alert Writer Running", "is_running"),
                    ))
                    evaluation = stats.get("evaluation")
                    if isinstance(evaluation, dict):
                        log_counters("ALERT EVALUATION SUMMARY", evaluation, (
                            ("Accepted Frames", "accepted_frames"),
                            ("Ignored Frames", "ignored_frames"),
                            ("Invalid Observations", "invalid_observations"),
                            ("Missing Observations", "missing_observations"),
                            ("Rejected Resources", "rejected_resources"),
                            ("Gap Resets", "gap_resets"),
                            ("Emitted Events", "emitted_events"),
                        ))
                    if not stopped:
                        self.alert_error.emit("Alert shutdown timeout; pending outcomes unresolved")
                        LOGGER.warning("Alert writer shutdown timeout")
                except Exception as error:
                    LOGGER.error("Alert shutdown error")
                    self.alert_error.emit(f"Alert shutdown error: {error}")

            self.status_changed.emit(
                "Stopped", "idle"
            )

    def stop(self, timeout=10000):
        """Request interruption and wait for shutdown."""

        if not self.isRunning():
            return True

        self.requestInterruption()

        return self.wait(timeout)
