
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QScrollArea,
)

from ui.widgets.metric_card import MetricCard
from ui.widgets.realtime_chart import RealtimeChart
from ui.widgets.core_usage_chart import CoreUsageChart


class CPUPage(QWidget):
    """Detailed CPU monitoring dashboard."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.core_charts = []
        self.info_labels = {}

        self.setup_ui()

    def setup_ui(self):

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            0, 0, 0, 0
        )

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

        content_layout.setSpacing(16)

        self.setup_metric_cards(
            content_layout
        )

        self.setup_total_chart(
            content_layout
        )

        self.setup_core_charts(
            content_layout
        )

        self.setup_processor_information(
            content_layout
        )

        content_layout.addStretch()

        scroll_area.setWidget(content)

        layout.addWidget(scroll_area)

    def setup_metric_cards(self, layout):

        cards = QGridLayout()

        cards.setSpacing(16)

        self.usage_card = MetricCard(
            title="CPU Usage",
            value="--%",
            subtitle="Total CPU utilization",
            accent_color="#60A5FA"
        )

        self.frequency_card = MetricCard(
            title="CPU Frequency",
            value="--",
            subtitle="Current frequency",
            accent_color="#2DD4BF",
            show_progress=False
        )

        self.physical_card = MetricCard(
            title="Physical Cores",
            value="--",
            subtitle="Physical CPU cores",
            show_progress=False
        )

        self.logical_card = MetricCard(
            title="Logical Cores",
            value="--",
            subtitle="Logical processors",
            show_progress=False
        )

        cards.addWidget(
            self.usage_card, 0, 0
        )

        cards.addWidget(
            self.frequency_card, 0, 1
        )

        cards.addWidget(
            self.physical_card, 1, 0
        )

        cards.addWidget(
            self.logical_card, 1, 1
        )

        cards.setColumnStretch(0, 1)
        cards.setColumnStretch(1, 1)

        layout.addLayout(cards)

    def setup_total_chart(self, layout):

        self.total_chart = RealtimeChart(
            title="Total CPU Utilization",
            max_points=60,
            y_range=(0, 100),
            unit="%"
        )

        self.total_chart.add_series(
            "CPU", "#60A5FA"
        )

        layout.addWidget(
            self.total_chart
        )

    def setup_core_charts(self, layout):

        title = QLabel(
            "Logical Processor Utilization"
        )

        title.setObjectName("sectionTitle")

        layout.addWidget(title)

        self.core_grid = QGridLayout()

        self.core_grid.setSpacing(12)

        for column in range(4):

            self.core_grid.setColumnStretch(
                column, 1
            )

        layout.addLayout(
            self.core_grid
        )

    def create_core_charts(self, count):

        while self.core_grid.count():

            item = self.core_grid.takeAt(0)

            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

        self.core_charts.clear()

        for index in range(count):

            chart = CoreUsageChart(
                core_index=index,
                max_points=60
            )

            self.core_charts.append(chart)

            row = index // 4
            column = index % 4

            self.core_grid.addWidget(
                chart, row, column
            )

    def setup_processor_information(self, layout):

        card = QFrame()

        card.setObjectName(
            "systemInfoCard"
        )

        card_layout = QVBoxLayout(card)

        card_layout.setContentsMargins(
            18, 18, 18, 18
        )

        card_layout.setSpacing(12)

        title = QLabel(
            "Processor Information"
        )

        title.setObjectName(
            "sectionTitle"
        )

        card_layout.addWidget(title)

        fields = [
            ("processor", "Processor"),
            ("architecture", "Architecture"),
            ("physical_cores", "Physical Cores"),
            ("logical_cores", "Logical Processors"),
            ("current_frequency", "Current Frequency"),
            ("min_frequency", "Minimum Frequency"),
            ("max_frequency", "Maximum Frequency"),
        ]

        for key, name in fields:

            row = QHBoxLayout()

            label = QLabel(name)

            label.setObjectName(
                "systemInfoLabel"
            )

            value = QLabel("--")

            value.setWordWrap(True)

            value.setObjectName(
                "systemInfoValue"
            )

            self.info_labels[key] = value

            row.addWidget(label)
            row.addStretch()
            row.addWidget(value)

            card_layout.addLayout(row)

        layout.addWidget(card)

    @staticmethod
    def format_frequency(value):

        if value is None or value <= 0:
            return "N/A"

        return f"{value / 1000:.2f} GHz"

    def update_snapshot(self, snapshot):
        """Update CPU metrics from a system snapshot."""

        cpu = snapshot["cpu"]
        system = snapshot["system"]

        usage = cpu["usage_percent"]

        frequency = cpu.get("frequency") or {}

        physical = cpu["physical_cores"]
        logical = cpu["logical_cores"]

        per_core = cpu.get("per_core_usage") or []

        # Metric cards

        self.usage_card.update_metric(
            value=f"{usage:.1f}%",
            progress=usage
        )

        self.frequency_card.set_value(
            self.format_frequency(
                frequency.get("current")
            )
        )

        self.physical_card.set_value(
            physical if physical is not None
            else "N/A"
        )

        self.logical_card.set_value(
            logical if logical is not None
            else "N/A"
        )

        # Total CPU chart

        self.total_chart.append_data(
            "CPU", usage
        )

        # Logical processor charts

        if len(self.core_charts) != len(per_core):

            self.create_core_charts(
                len(per_core)
            )

        for chart, core_usage in zip(
            self.core_charts,
            per_core
        ):

            chart.update_usage(core_usage)

        # Processor information

        self.info_labels["processor"].setText(
            str(system["processor"])
        )

        self.info_labels["architecture"].setText(
            str(system["architecture"])
        )

        self.info_labels["physical_cores"].setText(
            str(physical) if physical is not None
            else "N/A"
        )

        self.info_labels["logical_cores"].setText(
            str(logical) if logical is not None
            else "N/A"
        )

        self.info_labels["current_frequency"].setText(
            self.format_frequency(
                frequency.get("current")
            )
        )

        self.info_labels["min_frequency"].setText(
            self.format_frequency(
                frequency.get("min")
            )
        )

        self.info_labels["max_frequency"].setText(
            self.format_frequency(
                frequency.get("max")
            )
        )
