from config.app_logging import LOGGER

import math

from collections import defaultdict
from datetime import datetime, timezone
from statistics import mean

from PySide6.QtCore import (
    Qt,
    QDateTime,
    Slot,
)

from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QScrollArea,
    QComboBox,
    QPushButton,
    QDateTimeEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
)

from ui.widgets.metric_card import MetricCard
from ui.widgets.responsive_metric_grid import ResponsiveMetricGrid
from ui.widgets.historical_chart import HistoricalChart
from ui.widgets.status_indicator import StatusIndicator

from ui.controllers.history_controller import (
    HistoryController
)


class HistoryPage(QWidget):
    """Historical monitoring data dashboard."""

    def __init__(self, parent=None):

        super().__init__(parent)

        self.systems_loaded = False
        self._closing = False

        self.setup_ui()
        self.setup_controller()

    def setup_ui(self):

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        scroll_area = QScrollArea()

        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(
            QFrame.Shape.NoFrame
        )

        content = QWidget()

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 8, 0)
        content_layout.setSpacing(12)

        self.setup_filters(content_layout)
        self.setup_metric_cards(content_layout)
        self.setup_charts(content_layout)
        self.setup_statistics_table(content_layout)

        content_layout.addStretch()

        scroll_area.setWidget(content)

        layout.addWidget(scroll_area)

    def setup_filters(self, layout):

        card = QFrame()
        card.setObjectName("systemInfoCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 18)
        card_layout.setSpacing(12)

        title = QLabel("Query Filters")
        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        # System selection

        system_layout = QHBoxLayout()

        system_layout.addWidget(QLabel("System"))

        self.system_selector = QComboBox()

        self.reload_systems_button = QPushButton(
            "Reload Systems"
        )

        system_layout.addWidget(
            self.system_selector, 1
        )

        system_layout.addWidget(
            self.reload_systems_button
        )

        card_layout.addLayout(system_layout)

        # Time range selection

        range_layout = QHBoxLayout()

        range_layout.addWidget(QLabel("Time Range"))

        self.range_selector = QComboBox()

        self.range_selector.addItem(
            "Last Hour", 3600
        )

        self.range_selector.addItem(
            "Last 24 Hours", 86400
        )

        self.range_selector.addItem(
            "Last 7 Days", 604800
        )

        self.range_selector.addItem(
            "Custom", None
        )

        self.range_selector.setCurrentIndex(1)

        range_layout.addWidget(
            self.range_selector, 1
        )

        card_layout.addLayout(range_layout)

        # Start and end time

        dates = QGridLayout()

        self.start_input = QDateTimeEdit()
        self.end_input = QDateTimeEdit()

        for field in (
            self.start_input,
            self.end_input
        ):

            field.setCalendarPopup(True)

            field.setDisplayFormat(
                "dd/MM/yyyy HH:mm:ss"
            )

        dates.addWidget(QLabel("From"), 0, 0)
        dates.addWidget(QLabel("To"), 0, 1)

        dates.addWidget(self.start_input, 1, 0)
        dates.addWidget(self.end_input, 1, 1)

        dates.setColumnStretch(0, 1)
        dates.setColumnStretch(1, 1)

        card_layout.addLayout(dates)

        timezone_label = QLabel(
            "Time range uses local system time."
        )

        timezone_label.setObjectName(
            "systemInfoLabel"
        )

        card_layout.addWidget(timezone_label)

        # Query button

        self.load_button = QPushButton(
            "Load Historical Data"
        )

        self.load_button.setObjectName(
            "primaryButton"
        )

        self.load_button.setMinimumHeight(42)
        self.load_button.setEnabled(False)

        card_layout.addWidget(self.load_button)

        self.query_status = StatusIndicator(
            "Waiting for query", "idle"
        )

        card_layout.addWidget(self.query_status)

        layout.addWidget(card)

        self.range_selector.currentIndexChanged.connect(
            self.apply_time_range
        )

        self.reload_systems_button.clicked.connect(
            self.load_systems
        )

        self.load_button.clicked.connect(
            self.load_history
        )

        self.apply_time_range()

    def setup_metric_cards(self, layout):

        self.snapshot_card = MetricCard(
            title="Total Snapshots",
            accent_color="#60A5FA",
            subtitle="Selected time range",
            show_progress=False
        )

        self.cpu_card = MetricCard(
            title="Average CPU",
            accent_color="#2DD4BF",
            show_progress=False
        )

        self.memory_card = MetricCard(
            title="Average RAM",
            accent_color="#FBBF24",
            show_progress=False
        )

        self.peak_cpu_card = MetricCard(
            title="Peak CPU",
            accent_color="#C084FC",
            show_progress=False
        )

        self.metric_grid = ResponsiveMetricGrid(
            cards=[
                self.snapshot_card,
                self.cpu_card,
                self.memory_card,
                self.peak_cpu_card,
            ],
            breakpoint=900,
            spacing=12,
        )

        layout.addWidget(self.metric_grid)

    def setup_charts(self, layout):

        self.resource_chart = HistoricalChart(
            title="Historical CPU and Memory Usage",
            unit="%",
            y_range=(0, 100)
        )

        self.resource_chart.add_series(
            "CPU", "#60A5FA"
        )

        self.resource_chart.add_series(
            "RAM", "#FBBF24"
        )

        layout.addWidget(self.resource_chart)

        self.disk_chart = HistoricalChart(
            title="Historical Disk Usage",
            unit="%",
            y_range=(0, 100)
        )

        self.disk_chart.add_series(
            "Disk Usage", "#C084FC"
        )

        layout.addWidget(self.disk_chart)

        self.network_chart = HistoricalChart(
            title="Historical Network Traffic",
            unit="MiB/s"
        )

        self.network_chart.add_series(
            "Download", "#2DD4BF"
        )

        self.network_chart.add_series(
            "Upload", "#60A5FA"
        )

        layout.addWidget(self.network_chart)

    def setup_statistics_table(self, layout):

        card = QFrame()
        card.setObjectName("systemInfoCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 18)
        card_layout.setSpacing(12)

        title = QLabel("Historical Statistics")
        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        self.statistics_table = QTableWidget()

        self.statistics_table.setColumnCount(5)

        self.statistics_table.setHorizontalHeaderLabels([
            "Metric",
            "Minimum",
            "Maximum",
            "Average",
            "Samples",
        ])

        self.statistics_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.statistics_table.setAlternatingRowColors(
            True
        )

        self.statistics_table.verticalHeader().hide()

        self.statistics_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.statistics_table.setMinimumHeight(260)

        card_layout.addWidget(
            self.statistics_table
        )

        self.result_label = QLabel(
            "No historical data loaded"
        )

        self.result_label.setObjectName(
            "systemInfoLabel"
        )

        self.result_label.setWordWrap(True)

        card_layout.addWidget(self.result_label)

        layout.addWidget(card)

    def setup_controller(self):

        self.controller = HistoryController(self)

        self.controller.systems_ready.connect(
            self.on_systems_ready
        )

        self.controller.history_ready.connect(
            self.on_history_ready
        )

        self.controller.error_occurred.connect(
            self.on_query_error
        )

        self.controller.finished.connect(
            self.on_query_finished
        )

    def ensure_systems_loaded(self):

        if not self.systems_loaded:

            self.load_systems()

    @Slot()
    def apply_time_range(self):

        seconds = self.range_selector.currentData()

        custom = seconds is None

        self.start_input.setEnabled(custom)
        self.end_input.setEnabled(custom)

        if not custom:

            now = QDateTime.currentDateTime()

            self.end_input.setDateTime(now)

            self.start_input.setDateTime(
                now.addSecs(-seconds)
            )

    def set_busy(self, busy):

        self.load_button.setEnabled(
            not busy
            and self.system_selector.count() > 0
        )

        self.reload_systems_button.setEnabled(
            not busy
        )

        self.system_selector.setEnabled(
            not busy
        )

        self.range_selector.setEnabled(
            not busy
        )

        custom = (
            self.range_selector.currentData() is None
        )

        self.start_input.setEnabled(
            not busy and custom
        )

        self.end_input.setEnabled(
            not busy and custom
        )

    @Slot()
    def load_systems(self):

        if self._closing or self.controller.isRunning():
            return

        self.query_status.set_status(
            "Loading systems...", "info"
        )

        self.set_busy(True)

        self.controller.load_systems()

    @Slot(list)
    def on_systems_ready(self, systems):

        if self._closing:
            return

        self.system_selector.clear()

        for system in systems:

            self.system_selector.addItem(
                system["hostname"],
                system["system_id"]
            )

        self.systems_loaded = True

        if systems:

            self.query_status.set_status(
                f"{len(systems)} system(s) available",
                "success"
            )

        else:

            self.query_status.set_status(
                "No systems found",
                "warning"
            )

    @staticmethod
    def to_utc_datetime(qt_datetime):

        return datetime.fromtimestamp(
            qt_datetime.toMSecsSinceEpoch() / 1000,
            tz=timezone.utc
        ).replace(tzinfo=None)

    @Slot()
    def load_history(self):

        if self._closing or self.controller.isRunning():
            return

        system_id = self.system_selector.currentData()

        if system_id is None:

            self.query_status.set_status(
                "Select a system first",
                "warning"
            )

            return

        self.apply_time_range()

        start_time = self.to_utc_datetime(
            self.start_input.dateTime()
        )

        end_time = self.to_utc_datetime(
            self.end_input.dateTime()
        )

        if start_time >= end_time:

            self.query_status.set_status(
                "Invalid time range",
                "warning"
            )

            return

        if (end_time - start_time).total_seconds() > 604800:

            self.query_status.set_status(
                "Maximum query range is 7 days",
                "warning"
            )

            return

        self.set_busy(True)

        self.query_status.set_status(
            "Querying historical data...",
            "info"
        )

        self.controller.load_history(
            system_id,
            start_time,
            end_time
        )

    @staticmethod
    def timestamp(value):

        if isinstance(value, str):

            value = datetime.fromisoformat(value)

        if value.tzinfo is None:

            value = value.replace(
                tzinfo=timezone.utc
            )

        return value.timestamp()

    @staticmethod
    def format_local_time(value):

        if value.tzinfo is None:

            value = value.replace(
                tzinfo=timezone.utc
            )

        return value.astimezone().strftime(
            "%d/%m/%Y %H:%M:%S"
        )

    @staticmethod
    def aggregate_disk_usage(records):

        groups = defaultdict(
            lambda: {
                "collected_at": None,
                "total": 0,
                "used": 0
            }
        )

        for record in records:

            group = groups[record["snapshot_id"]]

            group["collected_at"] = record["collected_at"]

            group["total"] += record["total_bytes"]
            group["used"] += record["used_bytes"]

        result = []

        for snapshot_id, group in groups.items():

            total = group["total"]

            usage = (
                group["used"] / total * 100
                if total > 0 else float("nan")
            )

            result.append({
                "snapshot_id": snapshot_id,
                "collected_at": group["collected_at"],
                "usage_percent": usage,
            })

        return sorted(
            result,
            key=lambda item: (
                item["collected_at"],
                item["snapshot_id"]
            )
        )

    @staticmethod
    def extract_values(records, key, divisor=1):

        values = []

        for record in records:

            value = record.get(key)

            values.append(
                float(value) / divisor
                if value is not None
                else float("nan")
            )

        return values

    @staticmethod
    def valid_values(values):

        return [
            value for value in values
            if math.isfinite(value)
        ]

    def update_series(
        self,
        chart,
        series_name,
        records,
        key,
        divisor=1
    ):

        timestamps = [
            self.timestamp(record["collected_at"])
            for record in records
        ]

        values = self.extract_values(
            records,
            key,
            divisor
        )

        chart.set_series_data(
            series_name,
            timestamps,
            values
        )

        return self.valid_values(values)

    @staticmethod
    def format_percent(value):

        if value is None:
            return "N/A"

        return f"{value:.2f}%"

    def update_statistics(self, metrics):

        self.statistics_table.setRowCount(
            len(metrics)
        )

        for row, (name, values, unit) in enumerate(metrics):

            if values:

                minimum = f"{min(values):.3f} {unit}"
                maximum = f"{max(values):.3f} {unit}"
                average = f"{mean(values):.3f} {unit}"

            else:

                minimum = "N/A"
                maximum = "N/A"
                average = "N/A"

            items = [
                name,
                minimum,
                maximum,
                average,
                str(len(values)),
            ]

            for column, text in enumerate(items):

                item = QTableWidgetItem(text)

                if column > 0:

                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight |
                        Qt.AlignmentFlag.AlignVCenter
                    )

                self.statistics_table.setItem(
                    row, column, item
                )

    @Slot(dict)
    def on_history_ready(self, result):

        if self._closing:
            return

        try:

            self.display_history(result)

        except Exception as error:

            self.on_query_error(
                f"Display error: {error}"
            )

    def display_history(self, result):

        cpu = result["cpu"]
        memory = result["memory"]
        disk = result["disk"]
        network = result["network"]

        disk_usage = self.aggregate_disk_usage(disk)

        # Count unique snapshots represented in the result

        snapshot_ids = {
            row["snapshot_id"]

            for records in (
                cpu, memory, disk, network
            )

            for row in records
        }

        # CPU and memory chart

        cpu_values = self.update_series(
            self.resource_chart,
            "CPU",
            cpu,
            "usage_percent"
        )

        memory_values = self.update_series(
            self.resource_chart,
            "RAM",
            memory,
            "ram_usage_percent"
        )

        # Disk chart

        disk_values = self.update_series(
            self.disk_chart,
            "Disk Usage",
            disk_usage,
            "usage_percent"
        )

        # Network chart

        download_values = self.update_series(
            self.network_chart,
            "Download",
            network,
            "download_speed",
            1024 ** 2
        )

        upload_values = self.update_series(
            self.network_chart,
            "Upload",
            network,
            "upload_speed",
            1024 ** 2
        )

        for chart in (
            self.resource_chart,
            self.disk_chart,
            self.network_chart
        ):

            chart.fit_time_range()

        # Statistics cards

        self.snapshot_card.set_value(
            len(snapshot_ids)
        )

        self.cpu_card.set_value(
            self.format_percent(
                mean(cpu_values)
                if cpu_values else None
            )
        )

        self.memory_card.set_value(
            self.format_percent(
                mean(memory_values)
                if memory_values else None
            )
        )

        self.peak_cpu_card.set_value(
            self.format_percent(
                max(cpu_values)
                if cpu_values else None
            )
        )

        # Detailed statistics

        self.update_statistics([
            ("CPU Usage", cpu_values, "%"),
            ("RAM Usage", memory_values, "%"),
            ("Disk Usage", disk_values, "%"),
            ("Download", download_values, "MiB/s"),
            ("Upload", upload_values, "MiB/s"),
        ])

        self.result_label.setText(
            f"Query range: "
            f"{self.format_local_time(result['start_time'])}"
            f" - "
            f"{self.format_local_time(result['end_time'])}"
            f"\nCPU: {len(cpu)} | "
            f"Memory: {len(memory)} | "
            f"Disk records: {len(disk)} | "
            f"Network: {len(network)}"
        )

        if snapshot_ids:

            self.query_status.set_status(
                f"Loaded {len(snapshot_ids)} snapshots",
                "success"
            )

        else:

            self.query_status.set_status(
                "No data in selected time range",
                "warning"
            )

    @Slot(str)
    def on_query_error(self, message):

        if self._closing:
            return

        LOGGER.warning("History query error; see application status")

        self.query_status.set_status(
            "History query failed",
            "error"
        )

        for card in (
            self.snapshot_card,
            self.cpu_card,
            self.memory_card,
            self.peak_cpu_card
        ):

            card.set_value("--")

        for chart in (
            self.resource_chart,
            self.disk_chart,
            self.network_chart
        ):

            chart.clear_data()

        self.statistics_table.setRowCount(0)

        self.result_label.setText(message)

    @Slot()
    def on_query_finished(self):

        if not self._closing:

            self.set_busy(False)

    def is_busy(self):

        return self.controller.isRunning()

    def request_shutdown(self):

        self._closing = True

        if self.controller.isRunning():

            self.controller.requestInterruption()
