"""Local-only TCP telemetry demo with an explicitly started receiver."""
from PySide6.QtCore import QThread, QTimer, Signal, Slot
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QHeaderView, QHBoxLayout,
    QLabel, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout,
)
import pyqtgraph as pg

from services.telemetry_history import TelemetryHistory
from services.telemetry_transport import HOST, PORT, METRICS, TelemetryServer


class ReceiverWorker(QThread):
    ready = Signal(int)
    failed = Signal(str)

    def __init__(self, port, parent=None):
        super().__init__(parent)
        self.server = TelemetryServer(port)
        self.history = TelemetryHistory()

    def run(self):
        try:
            if self.isInterruptionRequested():
                return
            with self.server:
                if not self.isInterruptionRequested():
                    self.ready.emit(self.server.port)
                    self.server.serve_forever(self.history.append)
        except (OSError, RuntimeError, ValueError) as exc:
            if not self.isInterruptionRequested():
                self.failed.emit(str(exc))

    def request_stop(self):
        self.requestInterruption()
        self.server.stop()


class RemoteMonitoringDialog(QDialog):
    receiver_finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Remote Monitoring | Local TCP demonstration')
        self.setMinimumSize(760, 560)
        self.resize(960, 680)
        self.worker = None
        self._closing = False
        self._error = False
        self._displayed_ids = ()
        self._history = None
        self._state = {'accepted': 0, 'rejected': 0, 'clients': {}}

        layout = QVBoxLayout(self)
        label = QLabel('Localhost only (127.0.0.1) — opt-in telemetry. No MySQL writes. '
                       'Client IDs are labels, not authenticated devices.')
        label.setWordWrap(True)
        layout.addWidget(label)
        controls = QHBoxLayout()
        controls.addWidget(QLabel('TCP port'))
        self.port_input = QSpinBox()
        self.port_input.setRange(0, 65535)
        self.port_input.setSpecialValueText('Automatic')
        self.port_input.setValue(PORT)
        controls.addWidget(self.port_input)
        self.start_button = QPushButton('Start Server')
        self.stop_button = QPushButton('Stop Server')
        self.stop_button.setEnabled(False)
        controls.addWidget(self.start_button)
        controls.addWidget(self.stop_button)
        controls.addStretch()
        layout.addLayout(controls)
        self.status_label = QLabel('Stopped')
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.summary_label = QLabel()
        layout.addWidget(self.summary_label)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(['Client ID', 'CPU (%)', 'RAM (%)', 'Disk (%)', 'Collected UTC'])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().hide()
        layout.addWidget(self.table, 1)
        select = QHBoxLayout()
        select.addWidget(QLabel('Chart client'))
        self.client_selector = QComboBox()
        select.addWidget(self.client_selector, 1)
        layout.addLayout(select)
        self.plot = pg.PlotWidget()
        self.plot.setLabel('left', 'Usage', units='%')
        self.plot.setLabel('bottom', 'Recent sample index (oldest to newest)')
        self.plot.setYRange(0, 100, padding=0)
        self.plot.showGrid(x=True, y=True, alpha=0.2)
        self.plot.addLegend()
        self.curves = [self.plot.plot([], [], name=name, pen=pg.mkPen(color, width=2),
                                     symbol='o', symbolSize=4)
                       for name, color in [('CPU', '#60A5FA'), ('RAM', '#FBBF24'), ('Disk', '#2DD4BF')]]
        layout.addWidget(self.plot, 2)
        note = QLabel('Up to 60 received samples per ID in this session. Disk = drive containing user home. '
                      'IDs seen are not currently connected clients.')
        note.setWordWrap(True)
        layout.addWidget(note)
        close_button = QPushButton('Close')
        layout.addWidget(close_button)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.refresh)
        self.start_button.clicked.connect(self.start_server)
        self.stop_button.clicked.connect(self.stop_server)
        self.client_selector.currentIndexChanged.connect(self.refresh_chart)
        close_button.clicked.connect(self.reject)
        self.render_state()

    def is_busy(self):
        # Retain ownership until the finished slot runs, including during startup.
        return self.worker is not None

    @Slot()
    def start_server(self):
        if self.is_busy() or self._closing:
            return
        self._error = False
        self._state = {'accepted': 0, 'rejected': 0, 'clients': {}}
        worker = ReceiverWorker(self.port_input.value(), self)
        self.worker = worker
        self._history = worker.history
        self.render_state()
        self.start_button.setEnabled(False)
        self.port_input.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.status_label.setText('Starting...')
        worker.ready.connect(self.on_ready)
        worker.failed.connect(self.on_failed)
        worker.finished.connect(self.on_finished)
        worker.start()
        self.timer.start()

    @Slot(int)
    def on_ready(self, port):
        if (self.worker is not None and self.sender() is self.worker
                and not self.worker.isInterruptionRequested()):
            self.status_label.setText(f'Listening on {HOST}:{port} (local only)')

    @Slot(str)
    def on_failed(self, message):
        if self.worker is None or self.sender() is not self.worker:
            return
        self._error = True
        self.status_label.setText(f'Receiver error: {message}')

    @Slot()
    def stop_server(self):
        if self.worker is not None:
            self.stop_button.setEnabled(False)
            self.status_label.setText('Stopping...')
            self.worker.request_stop()

    @Slot()
    def on_finished(self):
        worker = self.worker
        # A queued signal from a previous session must not finalize a new one.
        if worker is None or self.sender() is not worker:
            return
        self._finish_worker(worker)

    def _finish_worker(self, worker):
        if self.worker is not worker:
            return
        # finished may be emitted before native thread cleanup is complete.
        # The receiver never waits for GUI work, so joining here is safe.
        worker.wait()
        self.timer.stop()
        self.refresh()
        self.worker = None
        worker.deleteLater()
        self.start_button.setEnabled(not self._closing)
        self.port_input.setEnabled(not self._closing)
        self.stop_button.setEnabled(False)
        if not self._error:
            self.status_label.setText('Stopped')
        self.receiver_finished.emit()

    def _stop_and_join(self):
        worker = self.worker
        if worker is None:
            return
        self.stop_server()
        # Do not return from a dialog close while a child QThread is running.
        # The server uses bounded accept/read/write timeouts and no GUI calls.
        # A synchronous join here also protects widget/test teardown, which
        # can destroy a widget immediately after calling close().
        self._finish_worker(worker)

    @Slot()
    def refresh(self):
        if self.worker is not None:
            self._state = self.worker.server.snapshot()
        self.render_state()

    def render_state(self):
        state = self._state
        ids = tuple(sorted(state['clients']))
        self.summary_label.setText(f"IDs seen: {len(ids)} | Accepted: {state['accepted']} | Rejected: {state['rejected']}")
        if ids != self._displayed_ids:
            selected = self.client_selector.currentText()
            self.client_selector.blockSignals(True)
            self.client_selector.clear()
            self.client_selector.addItems(ids)
            if selected in ids:
                self.client_selector.setCurrentText(selected)
            self.client_selector.blockSignals(False)
            self._displayed_ids = ids
        self.table.setRowCount(len(ids))
        for row, key in enumerate(ids):
            sample = state['clients'][key]
            values = [key, *(f'{sample[m]:.2f}' for m in METRICS), sample['collected_at']]
            for col, value in enumerate(values):
                item = self.table.item(row, col)
                if item is None:
                    self.table.setItem(row, col, QTableWidgetItem(value))
                elif item.text() != value:
                    item.setText(value)
        self.refresh_chart()

    @Slot()
    def refresh_chart(self):
        samples = self._history.series(self.client_selector.currentText()) if self._history else ()
        x = list(range(1, len(samples) + 1))
        for index, curve in enumerate(self.curves):
            curve.setData(x, [sample[index] for sample in samples])

    def done(self, result):
        self._stop_and_join()
        super().done(result)

    def reject(self):
        self._stop_and_join()
        super().reject()

    def closeEvent(self, event):
        self._stop_and_join()
        super().closeEvent(event)

    def request_shutdown(self):
        self._closing = True
        self.reject()
