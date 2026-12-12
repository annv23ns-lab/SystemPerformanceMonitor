
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QScrollArea,
)

from ui.widgets.metric_card import MetricCard
from ui.widgets.realtime_chart import RealtimeChart
from ui.widgets.status_indicator import StatusIndicator
from ui.widgets.database_status_card import DatabaseStatusCard
from ui.widgets.responsive_metric_grid import ResponsiveMetricGrid


class OverviewPage(QWidget):
    """System performance overview dashboard."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.system_labels = {}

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
        self.setup_chart(content_layout)
        self.setup_system_information(content_layout)
        self.setup_status_indicators(content_layout)
        self.setup_database_information(content_layout)

        content_layout.addStretch()

        scroll_area.setWidget(content)

        layout.addWidget(scroll_area)

    def setup_metric_cards(self, layout):
        """Create responsive resource metric cards."""

        self.cpu_card = MetricCard(
            title="CPU Usage",
            value="--%",
            subtitle="Waiting for data",
            accent_color="#60A5FA"
        )

        self.memory_card = MetricCard(
            title="Memory Usage",
            value="--%",
            subtitle="Waiting for data",
            accent_color="#FBBF24"
        )

        self.disk_card = MetricCard(
            title="Disk Usage",
            value="--%",
            subtitle="Waiting for data",
            accent_color="#C084FC"
        )

        self.network_card = MetricCard(
            title="Network Speed",
            value="--",
            subtitle="Waiting for data",
            accent_color="#2DD4BF",
            show_progress=False
        )

        # Responsive metric layout:
        # 4 columns on wide windows
        # 2 columns on narrow windows

        self.metric_grid = ResponsiveMetricGrid(
            cards=[
                self.cpu_card,
                self.memory_card,
                self.disk_card,
                self.network_card,
            ],
            breakpoint=900,
            spacing=12
        )

        layout.addWidget(self.metric_grid)

    def setup_chart(self, layout):
        """Create realtime CPU and memory chart."""

        self.chart = RealtimeChart(
            title="CPU and Memory Usage",
            max_points=60,
            y_range=(0, 100),
            unit="%"
        )

        self.chart.add_series(
            "CPU", "#60A5FA"
        )

        self.chart.add_series(
            "Memory", "#FBBF24"
        )

        layout.addWidget(self.chart)

    def setup_system_information(self, layout):
        """Create system information panel."""

        card = QFrame()

        card.setObjectName("systemInfoCard")

        card_layout = QVBoxLayout(card)

        card_layout.setContentsMargins(
            18, 18, 18, 18
        )

        card_layout.setSpacing(12)

        title = QLabel("System Information")

        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        fields = [
            ("hostname", "Hostname"),
            ("os", "Operating System"),
            ("architecture", "Architecture"),
            ("processor", "Processor"),
            ("memory", "Total Memory"),
            ("uptime", "Uptime"),
        ]

        for key, label_text in fields:

            row = QHBoxLayout()

            label = QLabel(label_text)

            label.setObjectName(
                "systemInfoLabel"
            )

            value = QLabel("--")

            value.setObjectName(
                "systemInfoValue"
            )

            value.setWordWrap(True)

            self.system_labels[key] = value

            row.addWidget(label)

            row.addStretch()

            row.addWidget(value)

            card_layout.addLayout(row)

        layout.addWidget(card)

    def setup_status_indicators(self, layout):
        """Create monitoring and database status indicators."""

        status_layout = QHBoxLayout()

        self.monitoring_status = StatusIndicator(
            "Monitoring: Idle",
            "idle"
        )

        self.database_status = StatusIndicator(
            "Database: Idle",
            "idle"
        )

        status_layout.addWidget(
            self.monitoring_status
        )

        status_layout.addWidget(
            self.database_status
        )

        layout.addLayout(status_layout)

    def setup_database_information(self, layout):
        """Create database persistence statistics panel."""

        self.database_card = DatabaseStatusCard()

        layout.addWidget(
            self.database_card
        )

    @staticmethod
    def format_bytes(value):
        """Convert bytes to human-readable binary units."""

        value = float(value)

        for unit in (
            "B",
            "KiB",
            "MiB",
            "GiB",
            "TiB"
        ):

            if value < 1024 or unit == "TiB":

                return f"{value:.2f} {unit}"

            value /= 1024

    @staticmethod
    def format_uptime(seconds):
        """Format system uptime."""

        seconds = max(0, int(seconds))

        days, seconds = divmod(seconds, 86400)

        hours, seconds = divmod(seconds, 3600)

        minutes, seconds = divmod(seconds, 60)

        return (
            f"{days}d {hours}h "
            f"{minutes}m {seconds}s"
        )

    def update_snapshot(self, snapshot):
        """Update realtime monitoring metrics."""

        system = snapshot["system"]

        cpu = snapshot["cpu"]

        memory = snapshot["memory"]

        disk = snapshot["disk"]

        network = snapshot["network"]

        # ==========================================
        # CPU Usage
        # ==========================================

        cpu_usage = cpu["usage_percent"]

        self.cpu_card.update_metric(
            value=f"{cpu_usage:.1f}%",
            subtitle=(
                f'{cpu["physical_cores"]} cores / '
                f'{cpu["logical_cores"]} threads'
            ),
            progress=cpu_usage
        )

        # ==========================================
        # Memory Usage
        # ==========================================

        ram = memory["ram"]

        ram_usage = ram["usage_percent"]

        self.memory_card.update_metric(
            value=f"{ram_usage:.1f}%",
            subtitle=(
                f'{self.format_bytes(ram["used"])} / '
                f'{self.format_bytes(ram["total"])}'
            ),
            progress=ram_usage
        )

        # ==========================================
        # Disk Usage
        # ==========================================

        partitions = disk["partitions"]

        if partitions:

            partition = partitions[0]

            disk_usage = partition["usage_percent"]

            self.disk_card.update_metric(
                value=f"{disk_usage:.1f}%",
                subtitle=(
                    f'{partition["mountpoint"]} | '
                    f'{self.format_bytes(partition["used"])} / '
                    f'{self.format_bytes(partition["total"])}'
                ),
                progress=disk_usage
            )

        else:

            self.disk_card.update_metric(
                value="N/A",
                subtitle="No partitions available",
                progress=0
            )

        # ==========================================
        # Network Speed
        # ==========================================

        network_io = network["io"]

        download = network_io["download_speed"]

        upload = network_io["upload_speed"]

        self.network_card.update_metric(
            value=f"{self.format_bytes(download)}/s",
            subtitle=(
                f"Upload: "
                f"{self.format_bytes(upload)}/s"
            )
        )

        # ==========================================
        # Realtime Charts
        # ==========================================

        self.chart.append_data(
            "CPU",
            cpu_usage
        )

        self.chart.append_data(
            "Memory",
            ram_usage
        )

        # ==========================================
        # System Information
        # ==========================================

        self.system_labels["hostname"].setText(
            str(system["hostname"])
        )

        self.system_labels["os"].setText(
            f'{system["os"]} '
            f'{system["os_release"]}'
        )

        self.system_labels["architecture"].setText(
            str(system["architecture"])
        )

        self.system_labels["processor"].setText(
            str(system["processor"])
        )

        self.system_labels["memory"].setText(
            self.format_bytes(
                ram["total"]
            )
        )

        self.system_labels["uptime"].setText(
            self.format_uptime(
                system["uptime_seconds"]
            )
        )

    def set_monitoring_status(
        self,
        text,
        state="idle"
    ):
        """Update monitoring service status."""

        self.monitoring_status.set_status(
            f"Monitoring: {text}",
            state
        )

    def set_database_status(
        self,
        text,
        state="idle"
    ):
        """Update database writer status."""

        self.database_status.set_status(
            f"Database: {text}",
            state
        )

        self.database_card.set_status(
            text,
            state
        )

    def update_database_statistics(self, stats):
        """Update database persistence statistics."""

        self.database_card.update_statistics(
            stats
        )
