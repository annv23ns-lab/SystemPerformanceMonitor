
from PySide6.QtCore import QThread, Signal

from database.historical_repository import (
    HistoricalRepository
)


class HistoryController(QThread):
    """Execute historical database queries in a worker thread."""

    systems_ready = Signal(list)
    history_ready = Signal(dict)
    error_occurred = Signal(str)

    def __init__(self, parent=None):

        super().__init__(parent)

        self.operation = None

        self.system_id = None
        self.start_time = None
        self.end_time = None

    def load_systems(self):

        if self.isRunning():
            return False

        self.operation = "systems"

        self.start()

        return True

    def load_history(
        self,
        system_id,
        start_time,
        end_time
    ):

        if self.isRunning():
            return False

        self.operation = "history"

        self.system_id = system_id
        self.start_time = start_time
        self.end_time = end_time

        self.start()

        return True

    def run(self):

        try:

            repository = HistoricalRepository()

            if self.operation == "systems":

                systems = repository.get_systems()

                if not self.isInterruptionRequested():

                    self.systems_ready.emit(systems)

            elif self.operation == "history":

                self.query_history(repository)

        except Exception as error:

            if not self.isInterruptionRequested():

                self.error_occurred.emit(
                    f"{type(error).__name__}: {error}"
                )

    def query_history(self, repository):

        arguments = (
            self.system_id,
            self.start_time,
            self.end_time
        )

        queries = {
            "cpu": repository.get_cpu_history,
            "memory": repository.get_memory_history,
            "disk": repository.get_disk_history,
            "network": repository.get_network_history,
        }

        result = {
            "system_id": self.system_id,
            "start_time": self.start_time,
            "end_time": self.end_time,
        }

        for name, query in queries.items():

            if self.isInterruptionRequested():
                return

            result[name] = query(*arguments)

        if not self.isInterruptionRequested():

            self.history_ready.emit(result)
