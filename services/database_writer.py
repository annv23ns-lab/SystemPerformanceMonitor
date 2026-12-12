import time
from copy import deepcopy
from queue import Queue, Empty, Full
from threading import Thread, Event, Lock

from database.connection import RetryableConnectionError
from database.repository import MonitoringRepository


class DatabaseWriter:
    """FIFO writer with bounded retry of pre-transaction connection errors."""

    def __init__(self, repository=None, queue_size=20, retry_window=90,
                 initial_retry_delay=1, max_retry_delay=5, shutdown_grace=15):
        if queue_size < 1 or retry_window < 0 or initial_retry_delay <= 0 or max_retry_delay < initial_retry_delay or shutdown_grace < 0:
            raise ValueError('Invalid writer configuration')
        self.repository = repository if repository is not None else MonitoringRepository()
        self.queue = Queue(maxsize=queue_size)
        self.retry_window = retry_window
        self.initial_retry_delay = initial_retry_delay
        self.max_retry_delay = max_retry_delay
        self.shutdown_grace = shutdown_grace
        self._stop_event = Event()
        self._lock = Lock()
        self._thread = None
        self._shutdown_deadline = None
        self.submitted_snapshots = 0
        self.successful_writes = 0
        self.failed_writes = 0
        self.dropped_snapshots = 0
        self.in_flight_snapshots = 0
        self.retry_attempts = 0
        self.recovered_snapshots = 0
        self.is_retrying = False
        self.last_snapshot_id = None
        self.last_write_time_ms = 0.0
        self.total_write_time_ms = 0.0
        self.last_error = None

    def start(self):
        with self._lock:
            if self.is_running():
                return
            self._stop_event.clear()
            self._shutdown_deadline = None
            self._thread = Thread(target=self._run, name='DatabaseWriter', daemon=True)
            self._thread.start()

    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    def submit(self, snapshot):
        with self._lock:
            if not self.is_running() or self._stop_event.is_set():
                return False
            try:
                self.queue.put_nowait(deepcopy(snapshot))
            except Full:
                self.dropped_snapshots += 1
                return False
            self.submitted_snapshots += 1
            return True

    def _deadline(self, retry_deadline):
        with self._lock:
            shutdown = self._shutdown_deadline
        return min(retry_deadline, shutdown) if shutdown is not None else retry_deadline

    def _retry_wait(self, delay, retry_deadline):
        until = time.monotonic() + delay
        while True:
            now = time.monotonic()
            remaining = min(until, self._deadline(retry_deadline)) - now
            if remaining <= 0:
                return now < self._deadline(retry_deadline)
            # Poll in small increments so shutdown shortens an ongoing backoff.
            time.sleep(min(0.1, remaining))

    def _write(self, snapshot):
        retry_deadline = time.monotonic() + self.retry_window
        delay = self.initial_retry_delay
        retried = False
        while True:
            start = time.perf_counter()
            try:
                snapshot_id = self.repository.save_snapshot(snapshot)
            except RetryableConnectionError as error:
                with self._lock:
                    self.last_error = f'{type(error).__name__}: {error}'
                    self.is_retrying = True
                if self._retry_wait(delay, retry_deadline):
                    with self._lock:
                        self.retry_attempts += 1
                    retried = True
                    delay = min(delay * 2, self.max_retry_delay)
                    continue
                break
            except Exception as error:
                # Includes uncertain COMMIT outcomes. Never replay automatically.
                with self._lock:
                    self.last_error = f'{type(error).__name__}: {error}'
                break
            else:
                elapsed = (time.perf_counter() - start) * 1000
                with self._lock:
                    self.successful_writes += 1
                    self.recovered_snapshots += int(retried)
                    self.last_snapshot_id = snapshot_id
                    self.last_write_time_ms = elapsed
                    self.total_write_time_ms += elapsed
                    self.last_error = None
                    self.in_flight_snapshots = 0
                    self.is_retrying = False
                return
        with self._lock:
            self.failed_writes += 1
            self.in_flight_snapshots = 0
            self.is_retrying = False

    def _run(self):
        while True:
            with self._lock:
                if self._shutdown_deadline is not None and time.monotonic() >= self._shutdown_deadline:
                    discarded = 0
                    while True:
                        try:
                            self.queue.get_nowait()
                        except Empty:
                            break
                        self.failed_writes += 1
                        discarded += 1
                        self.queue.task_done()
                    if discarded:
                        self.last_error = 'Shutdown deadline reached; queued snapshots not saved'
                    return
                try:
                    snapshot = self.queue.get_nowait()
                except Empty:
                    if self._stop_event.is_set():
                        return
                    snapshot = None
                else:
                    self.in_flight_snapshots = 1
            if snapshot is None:
                self._stop_event.wait(0.05)
                continue
            try:
                self._write(snapshot)
            finally:
                self.queue.task_done()

    def stop(self, timeout=15):
        with self._lock:
            if self._shutdown_deadline is None:
                self._shutdown_deadline = time.monotonic() + self.shutdown_grace
            self._stop_event.set()
            thread = self._thread
        if thread is not None:
            thread.join(timeout=timeout)
        return not self.is_running()

    def get_statistics(self):
        with self._lock:
            return {
                'submitted_snapshots': self.submitted_snapshots,
                'successful_writes': self.successful_writes,
                'failed_writes': self.failed_writes,
                'dropped_snapshots': self.dropped_snapshots,
                'pending_snapshots': self.queue.qsize(),
                'in_flight_snapshots': self.in_flight_snapshots,
                'retry_attempts': self.retry_attempts,
                'recovered_snapshots': self.recovered_snapshots,
                'is_retrying': self.is_retrying,
                'last_snapshot_id': self.last_snapshot_id,
                'last_write_time_ms': self.last_write_time_ms,
                'average_write_time_ms': self.total_write_time_ms / self.successful_writes if self.successful_writes else 0.0,
                'last_error': self.last_error,
                'is_running': self.is_running(),
            }
