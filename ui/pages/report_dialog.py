"""Report preview and exports run outside the Qt GUI thread."""
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QThread, Signal, Slot
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                               QPlainTextEdit, QPushButton, QFileDialog)

from services.report_service import ReportService
from services.report_export import ReportExporter


def generate(system_id, start, end):
    from database.historical_repository import HistoricalRepository
    from database.alert_repository import AlertRepository
    return ReportService(HistoricalRepository(), AlertRepository()).generate(system_id, start, end)


class ReportWorker(QThread):
    result_ready = Signal(object)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._task = None

    def run(self):
        try:
            self.result_ready.emit(self._task())
        except Exception as exc:
            self.failed.emit(f'{type(exc).__name__}: operation failed. Check range, database, output path and Excel dependency.')
        finally:
            self._task = None


class ReportDialog(QDialog):
    def __init__(self, parent=None, generator=generate, exporter=ReportExporter.export):
        super().__init__(parent)
        self.setWindowTitle('Performance Report')
        self.resize(1000, 680)
        self._generator = generator
        self._exporter = exporter
        self._report = None
        self._busy = False
        self._closing = False
        self._operation = None
        self.worker = ReportWorker(self)
        self.worker.result_ready.connect(self._result)
        self.worker.failed.connect(self._failure)
        self.worker.finished.connect(self._finished)
        layout = QVBoxLayout(self)
        self.range_label = QLabel('Select a system and time range in History.')
        self.range_label.setWordWrap(True)
        layout.addWidget(self.range_label)
        self.status_label = QLabel('Ready')
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(self.preview, 1)
        buttons = QHBoxLayout()
        self.csv_button = QPushButton('Export CSV')
        self.xlsx_button = QPushButton('Export Excel')
        self.close_button = QPushButton('Close')
        self.csv_button.clicked.connect(lambda: self.choose_export('.csv'))
        self.xlsx_button.clicked.connect(lambda: self.choose_export('.xlsx'))
        self.close_button.clicked.connect(self.close)
        buttons.addWidget(self.csv_button)
        buttons.addWidget(self.xlsx_button)
        buttons.addStretch(1)
        buttons.addWidget(self.close_button)
        layout.addLayout(buttons)
        self._controls()

    def is_busy(self):
        return self._busy or self.worker.isRunning()

    def _controls(self):
        allowed = not self._closing and not self.is_busy() and self._report is not None
        self.csv_button.setEnabled(allowed)
        self.xlsx_button.setEnabled(allowed)
        self.close_button.setEnabled(not self.is_busy())

    def _start(self, operation, task):
        if self.is_busy() or self._closing:
            return False
        self._operation = operation
        self._busy = True
        self.worker._task = task
        self._controls()
        self.worker.start()
        return True

    def open_report(self, system_id, start, end):
        if self.is_busy() or self._closing:
            return False
        self._report = None
        self.preview.clear()
        self.range_label.setText(f'System ID: {system_id} | {start.isoformat(sep=" ")} UTC — {end.isoformat(sep=" ")} UTC')
        self.status_label.setText('Generating report in background...')
        self.show()
        self.raise_()
        return self._start('generate', lambda: self._generator(system_id, start, end))

    def choose_export(self, extension):
        if self._report is None or self.is_busy() or self._closing:
            return
        directory = Path.home() / 'SPM_Reports'
        if not directory.is_dir():
            directory = Path.home()
        default = directory / ('performance_report_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + extension)
        path, _ = QFileDialog.getSaveFileName(self, 'Save new report (no overwrite)', str(default),
                                             'CSV files (*.csv)' if extension == '.csv' else 'Excel files (*.xlsx)')
        if not path:
            return
        if not Path(path).suffix:
            path += extension
        if Path(path).suffix.lower() != extension:
            self.status_label.setText(f'Choose a {extension} filename.')
            return
        self.export_to(path)

    def export_to(self, path):
        if self._report is None or self.is_busy() or self._closing:
            return False
        report = self._report  # frozen preview; never query the database again for export
        self.status_label.setText('Exporting report in background...')
        return self._start('export', lambda: self._exporter(report, path))

    @Slot(object)
    def _result(self, result):
        if self._closing:
            return
        if self._operation == 'generate':
            self._report = result
            self.preview.setPlainText(ReportService.render_text(result))
            self.status_label.setText('Report generated. Export the displayed report as CSV or Excel.')
        else:
            self.status_label.setText(f'Exported: {result}')

    @Slot(str)
    def _failure(self, message):
        if not self._closing:
            self.status_label.setText(message)

    @Slot()
    def _finished(self):
        self._busy = False
        self._operation = None
        self._controls()
        if self._closing:
            self.close()

    def request_shutdown(self):
        self._closing = True
        self._controls()
        if not self.is_busy():
            self.close()
        else:
            self.status_label.setText('Waiting for report operation to finish...')

    def reject(self):
        if not self.is_busy():
            super().reject()

    def closeEvent(self, event):
        if self.is_busy():
            self.status_label.setText('Please close after the current report operation finishes.')
            event.ignore()
        else:
            event.accept()
