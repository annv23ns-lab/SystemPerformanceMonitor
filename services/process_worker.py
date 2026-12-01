import time
from threading import Thread, Event, Lock
from datetime import datetime, timezone

from core.process_monitor import ProcessMonitor
from config.settings import settings


class ProcessWorker:

    def __init__(self):

        self.interval = settings.PROCESS_INTERVAL

        self._thread = None
        self._stop_event = Event()
        self._lock = Lock()

        self._data = None
        self._error = None
        self._updated_at = None
        self._collection_time_ms = None

    def start(self):

        if self._thread is not None:
            if self._thread.is_alive():
                return

        self._stop_event.clear()

        self._thread = Thread(
            target=self._run,
            name="ProcessWorker",
            daemon=True
        )

        self._thread.start()

    def _run(self):

        try:
            monitor = ProcessMonitor()

            # Wait for the first CPU sample
            if self._stop_event.wait(1):
                return

            while not self._stop_event.is_set():

                start_time = time.monotonic()

                try:
                    data = monitor.get_process_info(
                        limit=settings.TOP_PROCESS_LIMIT
                    )

                    elapsed = (
                        time.monotonic() - start_time
                    )

                    with self._lock:
                        self._data = data
                        self._error = None

                        self._updated_at = datetime.now(
                            timezone.utc
                        ).isoformat(timespec="milliseconds")

                        self._collection_time_ms = round(
                            elapsed * 1000, 2
                        )

                except Exception as error:
                    with self._lock:
                        self._error = str(error)

                remaining = max(
                    0,
                    self.interval -
                    (time.monotonic() - start_time)
                )

                self._stop_event.wait(remaining)

        except Exception as error:
            with self._lock:
                self._error = str(error)

    def get_snapshot(self):

        with self._lock:

            return {
                "data": self._data,
                "updated_at": self._updated_at,
                "collection_time_ms":
                    self._collection_time_ms,
                "error": self._error
            }

    def stop(self):

        self._stop_event.set()

        if self._thread is not None:
            self._thread.join()

    def is_running(self):

        return (
            self._thread is not None
            and self._thread.is_alive()
        )
