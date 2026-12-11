
import time

from copy import deepcopy
from queue import Queue, Empty, Full
from threading import Thread, Event, Lock

from database.repository import MonitoringRepository


class DatabaseWriter:
    """Write monitoring snapshots in a background thread."""

    def __init__(self, repository=None, queue_size=20):

        self.repository = (
            repository if repository is not None
            else MonitoringRepository()
        )

        self.queue = Queue(maxsize=queue_size)

        self._stop_event = Event()
        self._lock = Lock()
        self._thread = None

        self.submitted_snapshots = 0
        self.successful_writes = 0
        self.failed_writes = 0
        self.dropped_snapshots = 0

        self.last_snapshot_id = None
        self.last_write_time_ms = 0.0
        self.total_write_time_ms = 0.0
        self.last_error = None

    def start(self):
        """Start the background writer."""

        with self._lock:

            if self.is_running():
                return

            self._stop_event.clear()

            self._thread = Thread(
                target=self._run,
                name="DatabaseWriter",
                daemon=True
            )

            self._thread.start()

    def is_running(self):
        """Check whether the writer is running."""

        return (
            self._thread is not None
            and self._thread.is_alive()
        )

    def submit(self, snapshot):
        """Submit a snapshot without blocking on MySQL."""

        with self._lock:

            if (
                not self.is_running()
                or self._stop_event.is_set()
            ):
                return False

            try:
                self.queue.put_nowait(
                    deepcopy(snapshot)
                )

                self.submitted_snapshots += 1

                return True

            except Full:

                self.dropped_snapshots += 1

                return False

    def _run(self):
        """Process queued snapshots."""

        while (
            not self._stop_event.is_set()
            or not self.queue.empty()
        ):

            try:
                snapshot = self.queue.get(
                    timeout=0.2
                )

            except Empty:
                continue

            start_time = time.perf_counter()

            try:

                snapshot_id = (
                    self.repository.save_snapshot(
                        snapshot
                    )
                )

                elapsed = (
                    time.perf_counter() - start_time
                ) * 1000

                with self._lock:

                    self.successful_writes += 1

                    self.last_snapshot_id = (
                        snapshot_id
                    )

                    self.last_write_time_ms = (
                        elapsed
                    )

                    self.total_write_time_ms += (
                        elapsed
                    )

                    self.last_error = None

            except Exception as error:

                with self._lock:

                    self.failed_writes += 1

                    self.last_error = (
                        f"{type(error).__name__}: "
                        f"{error}"
                    )

            finally:
                self.queue.task_done()

    def stop(self, timeout=15):
        """Stop accepting data and flush queued snapshots."""

        with self._lock:
            self._stop_event.set()
            thread = self._thread

        if thread is not None:
            thread.join(timeout=timeout)

        return not self.is_running()

    def get_statistics(self):
        """Return background writer statistics."""

        with self._lock:

            average = (
                self.total_write_time_ms
                / self.successful_writes
                if self.successful_writes > 0
                else 0.0
            )

            return {
                "submitted_snapshots":
                    self.submitted_snapshots,

                "successful_writes":
                    self.successful_writes,

                "failed_writes":
                    self.failed_writes,

                "dropped_snapshots":
                    self.dropped_snapshots,

                "pending_snapshots":
                    self.queue.qsize(),

                "last_snapshot_id":
                    self.last_snapshot_id,

                "last_write_time_ms":
                    self.last_write_time_ms,

                "average_write_time_ms":
                    average,

                "last_error":
                    self.last_error,

                "is_running":
                    self.is_running(),
            }
