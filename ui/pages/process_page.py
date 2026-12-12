from datetime import datetime

from PySide6.QtCore import Slot

from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QScrollArea,
    QLineEdit,
    QComboBox,
)

from config.settings import settings

from ui.widgets.metric_card import MetricCard
from ui.widgets.responsive_metric_grid import ResponsiveMetricGrid
from ui.widgets.process_table import ProcessTable
from ui.widgets.status_indicator import StatusIndicator


class ProcessPage(QWidget):
    """Detailed process monitoring dashboard."""

    def __init__(self, parent=None):

        super().__init__(parent)

        self.process_data = {}
        self.last_updated_at = None

        self.setup_ui()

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

        content_layout.setContentsMargins(
            0, 0, 8, 0
        )

        content_layout.setSpacing(12)

        self.setup_metric_cards(content_layout)
        self.setup_process_table(content_layout)
        self.setup_worker_information(content_layout)

        content_layout.addStretch()

        scroll_area.setWidget(content)

        layout.addWidget(scroll_area)

    def setup_metric_cards(self, layout):

        self.total_card = MetricCard(
            title="Total Processes",
            value="--",
            subtitle="System process count",
            accent_color="#60A5FA",
            show_progress=False
        )

        self.collected_card = MetricCard(
            title="Collected Processes",
            value="--",
            subtitle="Successfully collected",
            accent_color="#2DD4BF",
            show_progress=False
        )

        self.collection_card = MetricCard(
            title="Collection Time",
            value="--",
            subtitle="Background process collection",
            accent_color="#4ADE80",
            show_progress=False
        )

        self.interval_card = MetricCard(
            title="Refresh Interval",
            value=f"{settings.PROCESS_INTERVAL:g}s",
            subtitle="Process worker interval",
            accent_color="#C084FC",
            show_progress=False
        )

        self.metric_grid = ResponsiveMetricGrid(
            cards=[
                self.total_card,
                self.collected_card,
                self.collection_card,
                self.interval_card,
            ],
            breakpoint=900,
            spacing=12,
        )

        layout.addWidget(self.metric_grid)

    def setup_process_table(self, layout):

        card = QFrame()
        card.setObjectName("systemInfoCard")

        card_layout = QVBoxLayout(card)

        card_layout.setContentsMargins(
            18, 18, 18, 18
        )

        card_layout.setSpacing(12)

        title = QLabel("Process Resource Usage")

        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        # Table toolbar

        toolbar = QHBoxLayout()

        self.mode_selector = QComboBox()

        self.mode_selector.addItem(
            "All Processes", "processes"
        )

        self.mode_selector.addItem(
            f"Top {settings.TOP_PROCESS_LIMIT} CPU",
            "top_cpu"
        )

        self.mode_selector.addItem(
            f"Top {settings.TOP_PROCESS_LIMIT} Memory",
            "top_memory"
        )

        self.mode_selector.setMinimumWidth(160)

        self.search_input = QLineEdit()

        self.search_input.setPlaceholderText(
            "Search process name or PID..."
        )

        self.search_input.setClearButtonEnabled(True)

        toolbar.addWidget(self.mode_selector)
        toolbar.addWidget(self.search_input, 1)

        card_layout.addLayout(toolbar)

        # Process table

        self.table = ProcessTable()

        card_layout.addWidget(self.table, 1)

        self.result_label = QLabel(
            "Waiting for process data"
        )

        self.result_label.setObjectName(
            "systemInfoLabel"
        )

        card_layout.addWidget(
            self.result_label
        )

        layout.addWidget(card)

        # Connect table controls

        self.mode_selector.currentIndexChanged.connect(
            self.on_mode_changed
        )

        self.search_input.textChanged.connect(
            self.on_search_changed
        )

    def setup_worker_information(self, layout):

        card = QFrame()

        card.setObjectName("systemInfoCard")

        card_layout = QVBoxLayout(card)

        card_layout.setContentsMargins(
            18, 18, 18, 18
        )

        card_layout.setSpacing(12)

        title = QLabel("Process Worker Information")

        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        self.worker_status = StatusIndicator(
            "Waiting for process data",
            "idle"
        )

        card_layout.addWidget(
            self.worker_status
        )

        self.worker_labels = {}

        fields = [
            ("updated_at", "Last Updated (Local Time)"),
            ("collection_time", "Collection Time"),
            ("total_processes", "Total Processes"),
            ("collected_processes", "Collected Processes"),
            ("error", "Last Error"),
        ]

        for key, name in fields:

            row = QHBoxLayout()

            label = QLabel(name)

            label.setObjectName(
                "systemInfoLabel"
            )

            value = QLabel("--")

            value.setObjectName(
                "systemInfoValue"
            )

            value.setWordWrap(True)

            self.worker_labels[key] = value

            row.addWidget(label)
            row.addStretch()
            row.addWidget(value)

            card_layout.addLayout(row)

        layout.addWidget(card)

    @staticmethod
    def format_timestamp(value):

        if not value:
            return "N/A"

        try:

            timestamp = datetime.fromisoformat(
                value
            )

            return timestamp.astimezone().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

        except (ValueError, TypeError):

            return str(value)

    def refresh_process_table(self):

        mode = self.mode_selector.currentData()

        processes = self.process_data.get(
            mode, []
        )

        self.table.set_processes(processes)

        self.update_result_label()

    def update_result_label(self):

        visible_count = self.table.rowCount()

        total_count = len(
            self.table.processes
        )

        self.result_label.setText(
            f"Showing {visible_count} "
            f"of {total_count} processes"
        )

    @Slot(int)
    def on_mode_changed(self, index):

        self.refresh_process_table()

        mode = self.mode_selector.currentData()

        if mode == "top_cpu":

            self.table.sort_by_cpu()

        elif mode == "top_memory":

            self.table.sort_by_memory()

    @Slot(str)
    def on_search_changed(self, query):

        self.table.set_search_query(query)

        self.update_result_label()

    def update_snapshot(self, snapshot):
        """Update process data from the shared snapshot."""

        process = snapshot["process"]

        metadata = snapshot["process_metadata"]

        is_ready = metadata["is_ready"]

        updated_at = metadata["updated_at"]

        error = metadata["error"]

        collection_time = metadata[
            "collection_time_ms"
        ]

        total = process["total_processes"]

        collected = process[
            "collected_processes"
        ]

        # Update metric cards

        self.total_card.set_value(
            total if total is not None
            else "--"
        )

        self.collected_card.set_value(
            collected if collected is not None
            else "--"
        )

        collection_text = (
            f"{collection_time:.2f} ms"
            if collection_time is not None
            else "--"
        )

        self.collection_card.set_value(
            collection_text
        )

        # Update worker status

        if error:

            self.worker_status.set_status(
                "Collection error - data may be stale",
                "error"
            )

        elif is_ready:

            self.worker_status.set_status(
                "Process data ready",
                "success"
            )

        else:

            self.worker_status.set_status(
                "Initializing",
                "info"
            )

        # Refresh only when a new process sample arrives

        if is_ready and (
            updated_at != self.last_updated_at
        ):

            self.process_data = process

            self.last_updated_at = updated_at

            self.refresh_process_table()

        # Update worker information

        information = {
            "updated_at": self.format_timestamp(
                updated_at
            ),

            "collection_time": collection_text,

            "total_processes": (
                str(total) if total is not None
                else "--"
            ),

            "collected_processes": (
                str(collected) if collected is not None
                else "--"
            ),

            "error": str(error) if error else "None",
        }

        for key, value in information.items():

            self.worker_labels[key].setText(value)
