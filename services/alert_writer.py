"""Independent FIFO alert persistence. All database I/O is worker-owned."""
from collections import deque
from threading import Condition, Thread
from time import monotonic
from math import isfinite

from database.alert_repository import AlertRepository
from services.alert_service import AlertEvent


class AlertWriter:
    def __init__(self, system, *, repository=None, queue_size=256,
                 retry_window=90, initial_retry_delay=1, max_retry_delay=5,
                 shutdown_grace=15, retryable_errors=None):
        if type(queue_size) is not int or queue_size < 1:
            raise ValueError('Invalid queue size')
        times = (retry_window, initial_retry_delay, max_retry_delay, shutdown_grace)
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and isfinite(x) for x in times) or not (retry_window >= 0 and 0 < initial_retry_delay <= max_retry_delay and shutdown_grace >= 0):
            raise ValueError('Invalid retry or shutdown settings')
        if retryable_errors is None:
            from database.connection import RetryableConnectionError
            retryable_errors = (RetryableConnectionError,)
        self._retryable = retryable_errors
        self._repo = repository if repository is not None else AlertRepository()
        self._system = dict(system)
        self._capacity = queue_size
        self._retry_window, self._initial, self._maximum, self._grace = times
        self._cv = Condition()
        self._queue = deque()
        self._thread = None
        self._deadline = None
        self._system_id = None
        self._status = 'not_started'
        self._last_error = None
        self._submitted = self._saved = self._failed = self._dropped = self._in_flight = 0
        self._retries = self._registration_retries = self._recovered = 0

    def start(self):
        with self._cv:
            if self._thread is not None or self._deadline is not None:
                raise RuntimeError('AlertWriter is single-use')
            self._status = 'registering'
            self._thread = Thread(target=self._run, name='AlertWriter', daemon=True)
            self._thread.start()

    @property
    def system_id(self):
        with self._cv:
            return self._system_id

    def submit(self, event):
        if not isinstance(event, AlertEvent):
            raise TypeError('Expected AlertEvent')
        with self._cv:
            if (self._deadline is not None or self._system_id is None or
                self._thread is None or not self._thread.is_alive() or
                event.system_id != self._system_id or len(self._queue) >= self._capacity):
                self._dropped += 1
                return False
            self._queue.append(event)
            self._submitted += 1
            self._cv.notify_all()
            return True

    def _wait_retry(self, delay, retry_deadline=None, *, registration=False):
        end = monotonic() + delay
        with self._cv:
            while True:
                now = monotonic()
                if registration and self._deadline is not None:
                    return False
                deadline = min(x for x in (retry_deadline, self._deadline, float('inf')) if x is not None)
                if now >= deadline:
                    return False
                if now >= end:
                    return True
                self._cv.wait(min(end, deadline) - now)

    def _register(self):
        delay = self._initial
        while True:
            with self._cv:
                if self._deadline is not None:
                    return False
            try:
                system_id = self._repo.register_system(self._system)
                if type(system_id) is not int or system_id <= 0:
                    raise ValueError('Registration returned invalid system_id')
            except self._retryable as error:
                with self._cv:
                    self._status = 'registration_retry'
                    self._last_error = f'{type(error).__name__}: {error}'
                if not self._wait_retry(delay, registration=True):
                    return False
                with self._cv:
                    self._registration_retries += 1
                delay = min(delay * 2, self._maximum)
            except Exception as error:
                with self._cv:
                    self._status = 'registration_failed'
                    self._last_error = f'{type(error).__name__}: {error}'
                return False
            else:
                with self._cv:
                    if self._deadline is not None:
                        return False
                    self._system_id = system_id
                    self._status, self._last_error = 'ready', None
                return True

    def _write(self, event):
        deadline = monotonic() + self._retry_window
        delay, retried = self._initial, False
        while True:
            try:
                self._repo.save_event(event)
            except self._retryable as error:
                with self._cv:
                    self._status = 'retrying'
                    self._last_error = f'{type(error).__name__}: {error}'
                if not self._wait_retry(delay, deadline):
                    break
                with self._cv:
                    self._retries += 1
                retried = True
                delay = min(delay * 2, self._maximum)
            except Exception as error:
                # Never replay execution/COMMIT errors automatically.
                with self._cv:
                    self._last_error = f'{type(error).__name__}: {error}'
                break
            else:
                with self._cv:
                    self._saved += 1
                    self._recovered += int(retried)
                    self._in_flight = 0
                    self._status, self._last_error = 'ready', None
                return
        with self._cv:
            self._failed += 1
            self._in_flight = 0
            self._status = 'write_error'

    def _run(self):
        try:
            if not self._register():
                return
            while True:
                with self._cv:
                    while not self._queue and self._deadline is None:
                        self._cv.wait()
                    if self._deadline is not None and (not self._queue or monotonic() >= self._deadline):
                        if self._queue:
                            self._failed += len(self._queue)
                            self._queue.clear()
                            self._last_error = 'Shutdown deadline: queued events not written'
                        return
                    event = self._queue.popleft()
                    self._in_flight = 1
                self._write(event)
        finally:
            with self._cv:
                if self._status != 'registration_failed':
                    self._status = 'stopped'
                self._cv.notify_all()

    def request_stop(self):
        with self._cv:
            if self._deadline is None:
                self._deadline = monotonic() + self._grace
            self._cv.notify_all()

    def stop(self, timeout=15):
        self.request_stop()
        if self._thread is not None:
            self._thread.join(timeout)
        return self._thread is None or not self._thread.is_alive()

    def get_statistics(self):
        with self._cv:
            return dict(system_id=self._system_id, status=self._status,
                        submitted_events=self._submitted, successful_writes=self._saved,
                        failed_writes=self._failed, dropped_events=self._dropped,
                        pending_events=len(self._queue), in_flight_events=self._in_flight,
                        retry_attempts=self._retries, registration_retries=self._registration_retries,
                        recovered_events=self._recovered, last_error=self._last_error,
                        is_running=self._thread is not None and self._thread.is_alive(),
                        queue_capacity=self._capacity)
