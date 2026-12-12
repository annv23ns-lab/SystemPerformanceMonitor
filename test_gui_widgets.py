
import sys
import random

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QGridLayout,
    QHBoxLayout,
)

from ui.app import create_application

from ui.widgets.metric_card import MetricCard
from ui.widgets.realtime_chart import RealtimeChart
from ui.widgets.status_indicator import StatusIndicator


class WidgetTestWindow(QWidget):
    """Test reusable GUI components."""

    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            "Reusable Widgets Test"
        )

        self.resize(1100, 750)

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            24, 24, 24, 24
        )

        layout.setSpacing(16)

        # Metric Cards

        cards = QGridLayout()
        cards.setSpacing(16)

        self.cpu_card = MetricCard(
            "CPU Usage",
            accent_color="#60A5FA"
        )

        self.memory_card = MetricCard(
            "Memory Usage",
            accent_color="#FBBF24"
        )

        self.disk_card = MetricCard(
            "Disk Usage",
            accent_color="#C084FC"
        )

        self.network_card = MetricCard(
            "Network Speed",
            accent_color="#2DD4BF",
            show_progress=False
        )

        cards.addWidget(self.cpu_card, 0, 0)
        cards.addWidget(self.memory_card, 0, 1)
        cards.addWidget(self.disk_card, 1, 0)
        cards.addWidget(self.network_card, 1, 1)

        layout.addLayout(cards)

        # Realtime Chart

        self.chart = RealtimeChart(
            "CPU and Memory - Simulated Data"
        )

        self.chart.add_series(
            "CPU", "#60A5FA"
        )

        self.chart.add_series(
            "Memory", "#FBBF24"
        )

        layout.addWidget(self.chart, 1)

        # Status Indicators

        statuses = QHBoxLayout()

        statuses.addWidget(
            StatusIndicator(
                "Connected", "success"
            )
        )

        statuses.addWidget(
            StatusIndicator(
                "Warning", "warning"
            )
        )

        statuses.addWidget(
            StatusIndicator(
                "Disconnected", "error"
            )
        )

        layout.addLayout(statuses)

        # Static disk data

        self.disk_card.update_metric(
            "65.7%",
            "164.48 / 250.30 GiB",
            65.7
        )

        # Realtime update timer

        self.timer = QTimer(self)

        self.timer.timeout.connect(
            self.update_data
        )

        self.update_data()

        self.timer.start(1000)

    def update_data(self):
        """Generate simulated monitoring data."""

        cpu = random.uniform(5, 60)
        memory = random.uniform(70, 85)
        network = random.uniform(10, 500)

        self.cpu_card.update_metric(
            f"{cpu:.1f}%",
            "Simulated CPU usage",
            cpu
        )

        self.memory_card.update_metric(
            f"{memory:.1f}%",
            "Simulated memory usage",
            memory
        )

        self.network_card.update_metric(
            f"{network:.1f} KiB/s",
            "Simulated download speed"
        )

        self.chart.append_data(
            "CPU", cpu
        )

        self.chart.append_data(
            "Memory", memory
        )


def main():

    app = create_application()

    window = WidgetTestWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
