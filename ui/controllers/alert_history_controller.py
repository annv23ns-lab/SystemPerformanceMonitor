"""One bounded background database operation at a time."""
from PySide6.QtCore import QThread, Signal
from database.alert_repository import AlertRepository


class AlertHistoryController(QThread):
    loaded = Signal(object)
    failed = Signal(str)
    acknowledged = Signal(object)

    def __init__(self, parent=None, repository=None):
        super().__init__(parent)
        self.repository = repository if repository is not None else AlertRepository()
        self._job = None

    def load(self, system_id, start, end, **filters):
        if self.isRunning():
            return False
        self._job = ('load', (system_id, start, end), filters)
        self.start()
        return True

    def acknowledge(self, system_id, event_key):
        if self.isRunning():
            return False
        self._job = ('acknowledge', (system_id, event_key), {})
        self.start()
        return True

    def run(self):
        try:
            action, args, kwargs = self._job
            if action == 'load':
                self.loaded.emit(self.repository.get_events(*args, **kwargs))
            else:
                row = self.repository.acknowledge(*args)
                if row is None:
                    raise ValueError('Event no longer exists for this system')
                self.acknowledged.emit(row)
        except Exception as exc:
            self.failed.emit(f'{type(exc).__name__}: {exc}')
