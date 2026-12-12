"""Live alert state, session events and committed alert history."""
from collections import deque
from datetime import datetime, timedelta, timezone
from PySide6.QtCore import Slot, Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QTabWidget)
from ui.controllers.alert_history_controller import AlertHistoryController


def local_time(value):
    if value is None:
        return '—'
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone().strftime('%Y-%m-%d %H:%M:%S')


class AlertsPage(QWidget):
    """GUI-only state; never performs database I/O in slots."""
    HISTORY_LIMIT = 200
    SESSION_LIMIT = 200

    def __init__(self, parent=None, repository=None):
        super().__init__(parent)
        self.controller = AlertHistoryController(self, repository)
        self.system_id = None
        self._active = ()
        self._session = deque(maxlen=self.SESSION_LIMIT)
        self._history = []
        self._stats = {}
        self._closing = False
        self._busy = False
        self._error = ''
        self._build()
        self.controller.loaded.connect(self._history_loaded)
        self.controller.acknowledged.connect(self._acknowledged)
        self.controller.failed.connect(self._query_failed)
        self.controller.finished.connect(self._finished)

    @staticmethod
    def _table(headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setStretchLastSection(True)
        table.setAlternatingRowColors(True)
        return table

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.summary = QLabel('Alert engine: waiting for registration')
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.live_error = QLabel('')
        self.live_error.setWordWrap(True)
        layout.addWidget(self.live_error)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        live = QWidget()
        live_layout = QVBoxLayout(live)
        live_layout.addWidget(QLabel('Current session only. Missing data does not mean recovery.'))
        self.active_table = self._table(['Metric', 'Resource', 'Severity', 'Value', 'Data', 'Activated (local)'])
        live_layout.addWidget(self.active_table)
        live_layout.addWidget(QLabel('Latest generated events (not a database receipt)'))
        self.session_table = self._table(['Time (local)', 'Metric', 'Resource', 'Event', 'Severity', 'Value'])
        live_layout.addWidget(self.session_table)
        self.tabs.addTab(live, 'Live alerts')
        history = QWidget()
        history_layout = QVBoxLayout(history)
        filters = QHBoxLayout()
        self.period = QComboBox()
        for label, hours in [('Last hour', 1), ('Last 24 hours', 24), ('Last 7 days', 168)]:
            self.period.addItem(label, hours)
        self.period.setCurrentIndex(1)
        self.metric_combo = QComboBox()
        self.metric_combo.addItem('All metrics', None)
        for metric in ('cpu', 'ram', 'swap', 'disk'):
            self.metric_combo.addItem(metric.upper(), metric)
        self.severity = QComboBox()
        self.severity.addItem('All severities', None)
        for severity in ('warning', 'critical', 'normal'):
            self.severity.addItem(severity.title(), severity)
        self.refresh_button = QPushButton('Load history')
        for widget in (self.period, self.metric_combo, self.severity, self.refresh_button):
            filters.addWidget(widget)
        history_layout.addLayout(filters)
        self.history_status = QLabel('Load committed history after the system is registered.')
        self.history_status.setWordWrap(True)
        history_layout.addWidget(self.history_status)
        self.history_table = self._table(['Time (local)', 'Metric', 'Resource', 'Event', 'Severity', 'Value', 'Acknowledged (local)'])
        history_layout.addWidget(self.history_table, 1)
        self.ack_button = QPushButton('Acknowledge selected event')
        history_layout.addWidget(self.ack_button)
        history_layout.addWidget(QLabel('Acknowledging an event does not clear or recover an active alert.'))
        self.tabs.addTab(history, 'Committed history')
        self.refresh_button.clicked.connect(self.load_history)
        self.ack_button.clicked.connect(self.acknowledge_selected)
        self.history_table.itemSelectionChanged.connect(self._controls)
        for combo in (self.period, self.metric_combo, self.severity):
            combo.currentIndexChanged.connect(self._filter_changed)
        self._controls()

    def _fill(self, table, rows):
        table.setUpdatesEnabled(False)
        try:
            table.clearSelection()
            table.clearContents()
            table.setRowCount(len(rows))
            for i, row in enumerate(rows):
                for j, value in enumerate(row):
                    item = QTableWidgetItem(str(value))
                    table.setItem(i, j, item)
        finally:
            table.setUpdatesEnabled(True)

    def showEvent(self, event):
        super().showEvent(event)
        self._render_live()

    @Slot(object)
    def set_active_alerts(self, alerts):
        new = tuple(alerts)
        if new == self._active:
            return
        self._active = new
        if self.isVisible() and not self._closing:
            self._render_active()

    @Slot(object)
    def add_events(self, events):
        self._session.extend(events)
        if self.isVisible() and not self._closing:
            self._render_session()

    @Slot(dict)
    def set_statistics(self, stats):
        if self._closing:
            return
        self._stats = dict(stats)
        system_id = stats.get('system_id')
        if system_id != self.system_id:
            self.system_id = system_id
            self._history = []
            self._render_history()
        if self.isVisible() and not self._closing:
            self._render_summary()
        self._controls()

    @Slot(str)
    def set_error(self, message):
        self._error = message
        if self.isVisible() and not self._closing:
            self.live_error.setText(message)

    def _render_summary(self):
        s = self._stats
        text = (f"Engine / writer: {s.get('status', 'initializing')} | "
                f"Active: {s.get('active_alerts', 0)} | Saved: {s.get('successful_writes', 0)} | "
                f"Pending: {s.get('pending_events', 0)} | In-flight: {s.get('in_flight_events', 0)} | "
                f"Failed: {s.get('failed_writes', 0)} | Dropped: {s.get('dropped_events', 0)}")
        if self.summary.text() != text:
            self.summary.setText(text)
        self.live_error.setText(self._error or s.get('last_error') or s.get('last_evaluation_error') or '')

    def _render_active(self):
        self._fill(self.active_table, [(a.metric.upper(), a.resource_key, a.severity.value.upper(),
            f'{a.last_value:.2f}%', 'Available' if a.data_available else 'Missing / stale',
            local_time(a.activated_at)) for a in self._active])

    def _render_session(self):
        self._fill(self.session_table, [(local_time(e.created_at), e.metric.upper(), e.resource_key,
            e.event_type.value, e.severity.value.upper(), f'{e.metric_value:.2f}%')
            for e in reversed(self._session)])

    def _render_live(self):
        self._render_summary()
        self._render_active()
        self._render_session()

    def _render_history(self):
        self._fill(self.history_table, [(local_time(r['created_at']), r['metric'].upper(),
            r['resource_key'], r['event_type'], r['severity'].upper(), f"{r['metric_value']:.2f}%",
            local_time(r['acknowledged_at'])) for r in self._history])
        self._controls()

    def _selected(self):
        row = self.history_table.currentRow()
        if 0 <= row < len(self._history) and self.history_table.selectedItems():
            return self._history[row]
        return None

    def _controls(self):
        ready = self.system_id is not None and not self._closing and not self._busy
        self.refresh_button.setEnabled(ready)
        for combo in (self.period, self.metric_combo, self.severity):
            combo.setEnabled(not self._busy and not self._closing)
        row = self._selected()
        self.ack_button.setEnabled(bool(ready and row and row['severity'] != 'normal' and row['acknowledged_at'] is None))

    @Slot()
    def _filter_changed(self):
        self._history = []
        self._render_history()
        self.history_status.setText('Filters changed. Load history to query these filters.')

    @Slot()
    def load_history(self):
        if self._closing or self._busy or self.system_id is None:
            return
        end = datetime.now(timezone.utc)
        start = end - timedelta(hours=self.period.currentData())
        self._history = []
        self._render_history()
        self._busy = True
        self._controls()
        self.history_status.setText('Loading committed events…')
        if not self.controller.load(self.system_id, start, end, metric=self.metric_combo.currentData(),
                                    severity=self.severity.currentData(), limit=self.HISTORY_LIMIT):
            self._query_failed('History worker is busy')
            self._finished()

    @Slot()
    def acknowledge_selected(self):
        row = self._selected()
        if self._closing or self._busy or self.system_id is None or not row or row['severity'] == 'normal' or row['acknowledged_at'] is not None:
            return
        self._busy = True
        self._controls()
        self.history_status.setText('Saving acknowledgement…')
        if not self.controller.acknowledge(self.system_id, row['event_key']):
            self._query_failed('History worker is busy')
            self._finished()

    @Slot(object)
    def _history_loaded(self, rows):
        if self._closing:
            return
        self._history = [r for r in rows if r['system_id'] == self.system_id]
        self._render_history()
        self.history_status.setText(f'Loaded {len(self._history)} committed events (latest {self.HISTORY_LIMIT} maximum).')

    @Slot(object)
    def _acknowledged(self, row):
        if self._closing:
            return
        self._history = [row if r['event_key'] == row['event_key'] and r['system_id'] == row['system_id'] else r for r in self._history]
        self._render_history()
        self.history_status.setText('Acknowledgement saved. Active alert state unchanged.')

    @Slot(str)
    def _query_failed(self, message):
        if not self._closing:
            self.history_status.setText(f'Database operation failed: {message}. Reload to verify state.')

    @Slot()
    def _finished(self):
        self._busy = False
        self._controls()

    def is_busy(self):
        return self.controller.isRunning()

    def request_shutdown(self):
        self._closing = True
        self._controls()
