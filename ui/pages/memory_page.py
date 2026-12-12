from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QScrollArea,
    QProgressBar,
)

from ui.widgets.metric_card import MetricCard
from ui.widgets.responsive_metric_grid import ResponsiveMetricGrid
from ui.widgets.realtime_chart import RealtimeChart


class MemoryPage(QWidget):
    """Detailed RAM and swap monitoring dashboard."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.info_labels = {}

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
        self.setup_memory_composition(content_layout)
        self.setup_chart(content_layout)
        self.setup_memory_information(content_layout)

        content_layout.addStretch()

        scroll_area.setWidget(content)

        layout.addWidget(scroll_area)

    def setup_metric_cards(self, layout):

        self.ram_card = MetricCard(
            title="RAM Usage",
            value="--%",
            subtitle="Waiting for data",
            accent_color="#FBBF24"
        )

        self.available_card = MetricCard(
            title="Available RAM",
            value="--",
            subtitle="Available physical memory",
            accent_color="#4ADE80",
            show_progress=False
        )

        self.total_card = MetricCard(
            title="Total RAM",
            value="--",
            subtitle="Physical memory capacity",
            accent_color="#60A5FA",
            show_progress=False
        )

        self.swap_card = MetricCard(
            title="Swap Usage",
            value="--%",
            subtitle="Waiting for data",
            accent_color="#C084FC"
        )

        self.metric_grid = ResponsiveMetricGrid(
            cards=[
                self.ram_card,
                self.available_card,
                self.total_card,
                self.swap_card,
            ],
            breakpoint=900,
            spacing=12,
        )

        layout.addWidget(self.metric_grid)

    def setup_memory_composition(self, layout):

        card = QFrame()
        card.setObjectName("systemInfoCard")

        card_layout = QVBoxLayout(card)

        card_layout.setContentsMargins(
            18, 18, 18, 18
        )

        card_layout.setSpacing(12)

        title = QLabel("Physical Memory Composition")

        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        self.composition_bar = QProgressBar()

        self.composition_bar.setObjectName(
            "memoryComposition"
        )

        self.composition_bar.setRange(0, 1000)
        self.composition_bar.setValue(0)

        self.composition_bar.setTextVisible(False)

        card_layout.addWidget(
            self.composition_bar
        )

        labels = QHBoxLayout()

        self.used_label = QLabel("Used: --")

        self.used_label.setObjectName(
            "memoryUsedLabel"
        )

        self.available_label = QLabel("Available: --")

        self.available_label.setObjectName(
            "memoryAvailableLabel"
        )

        labels.addWidget(self.used_label)
        labels.addStretch()
        labels.addWidget(self.available_label)

        card_layout.addLayout(labels)

        layout.addWidget(card)

    def setup_chart(self, layout):

        self.chart = RealtimeChart(
            title="RAM and Swap Utilization",
            max_points=60,
            y_range=(0, 100),
            unit="%"
        )

        self.chart.add_series(
            "RAM", "#FBBF24"
        )

        self.chart.add_series(
            "Swap", "#C084FC"
        )

        layout.addWidget(self.chart)

    def setup_memory_information(self, layout):

        card = QFrame()
        card.setObjectName("systemInfoCard")

        card_layout = QVBoxLayout(card)

        card_layout.setContentsMargins(
            18, 18, 18, 18
        )

        card_layout.setSpacing(12)

        title = QLabel("Memory Information")
        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        fields = [
            ("ram_total", "Total Physical Memory"),
            ("ram_used", "Used Physical Memory"),
            ("ram_available", "Available Memory"),
            ("ram_free", "Free Memory"),
            ("ram_usage", "RAM Utilization"),
            ("swap_total", "Total Swap"),
            ("swap_used", "Used Swap"),
            ("swap_free", "Free Swap"),
            ("swap_usage", "Swap Utilization"),
        ]

        for key, name in fields:

            row = QHBoxLayout()

            label = QLabel(name)
            label.setObjectName("systemInfoLabel")

            value = QLabel("--")
            value.setObjectName("systemInfoValue")

            self.info_labels[key] = value

            row.addWidget(label)
            row.addStretch()
            row.addWidget(value)

            card_layout.addLayout(row)

        layout.addWidget(card)

    @staticmethod
    def format_bytes(value):

        if value is None:
            return "N/A"

        value = float(value)

        for unit in ("B", "KiB", "MiB", "GiB", "TiB"):

            if value < 1024 or unit == "TiB":
                return f"{value:.2f} {unit}"

            value /= 1024

    def update_snapshot(self, snapshot):
        """Update memory metrics from a system snapshot."""

        memory = snapshot["memory"]

        ram = memory["ram"]
        swap = memory["swap"]

        ram_total = ram["total"]
        ram_used = ram["used"]
        ram_available = ram["available"]
        ram_free = ram["free"]
        ram_usage = ram["usage_percent"]

        swap_total = swap["total"]
        swap_used = swap["used"]
        swap_free = swap["free"]
        swap_usage = swap["usage_percent"]

        # RAM metric cards

        self.ram_card.update_metric(
            value=f"{ram_usage:.1f}%",
            subtitle=(
                f"{self.format_bytes(ram_used)} / "
                f"{self.format_bytes(ram_total)}"
            ),
            progress=ram_usage
        )

        self.available_card.set_value(
            self.format_bytes(ram_available)
        )

        self.total_card.set_value(
            self.format_bytes(ram_total)
        )

        # Swap metric card

        if swap_total > 0:

            self.swap_card.update_metric(
                value=f"{swap_usage:.1f}%",
                subtitle=(
                    f"{self.format_bytes(swap_used)} / "
                    f"{self.format_bytes(swap_total)}"
                ),
                progress=swap_usage
            )

        else:

            self.swap_card.update_metric(
                value="N/A",
                subtitle="Swap not configured",
                progress=0
            )

        # Physical memory composition
        # Based on total and available memory

        composition_used = max(
            0, ram_total - ram_available
        )

        composition_usage = (
            composition_used / ram_total * 100
            if ram_total > 0
            else 0
        )

        composition_usage = max(
            0, min(100, composition_usage)
        )

        self.composition_bar.setValue(
            round(composition_usage * 10)
        )

        self.used_label.setText(
            f"Used: {self.format_bytes(composition_used)}"
        )

        self.available_label.setText(
            f"Available: {self.format_bytes(ram_available)}"
        )

        # Realtime chart

        self.chart.append_data(
            "RAM", ram_usage
        )

        self.chart.append_data(
            "Swap",
            swap_usage if swap_total > 0
            else float("nan")
        )

        # Detailed information

        information = {
            "ram_total": self.format_bytes(ram_total),
            "ram_used": self.format_bytes(ram_used),
            "ram_available": self.format_bytes(ram_available),
            "ram_free": self.format_bytes(ram_free),
            "ram_usage": f"{ram_usage:.1f}%",
            "swap_total": self.format_bytes(swap_total),
            "swap_used": self.format_bytes(swap_used),
            "swap_free": self.format_bytes(swap_free),
            "swap_usage": (
                f"{swap_usage:.1f}%"
                if swap_total > 0 else "N/A"
            ),
        }

        for key, value in information.items():

            self.info_labels[key].setText(value)
