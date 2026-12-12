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


class DiskPage(QWidget):
    """Detailed disk capacity and I/O monitoring dashboard."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.partition_widgets = {}
        self.info_labels = {}

        self.setup_ui()

    def setup_ui(self):

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 8, 0)
        content_layout.setSpacing(12)

        self.setup_metric_cards(content_layout)
        self.setup_partitions(content_layout)
        self.setup_chart(content_layout)
        self.setup_io_information(content_layout)

        content_layout.addStretch()

        scroll_area.setWidget(content)
        layout.addWidget(scroll_area)

    def setup_metric_cards(self, layout):

        self.capacity_card = MetricCard(
            title="Total Capacity",
            value="--",
            subtitle="Monitored partitions",
            accent_color="#60A5FA",
            show_progress=False
        )

        self.usage_card = MetricCard(
            title="Disk Usage",
            value="--%",
            subtitle="Waiting for data",
            accent_color="#C084FC"
        )

        self.read_card = MetricCard(
            title="Read Speed",
            value="--",
            subtitle="Current read throughput",
            accent_color="#4ADE80",
            show_progress=False
        )

        self.write_card = MetricCard(
            title="Write Speed",
            value="--",
            subtitle="Current write throughput",
            accent_color="#FBBF24",
            show_progress=False
        )

        self.metric_grid = ResponsiveMetricGrid(
            cards=[
                self.capacity_card,
                self.usage_card,
                self.read_card,
                self.write_card,
            ],
            breakpoint=900,
            spacing=12,
        )

        layout.addWidget(self.metric_grid)

    def setup_partitions(self, layout):

        card = QFrame()
        card.setObjectName("systemInfoCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 18)
        card_layout.setSpacing(16)

        title = QLabel("Disk Partitions")
        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        self.partition_layout = QVBoxLayout()
        self.partition_layout.setSpacing(12)

        self.empty_label = QLabel(
            "Waiting for partition information"
        )

        self.empty_label.setObjectName(
            "systemInfoLabel"
        )

        self.partition_layout.addWidget(
            self.empty_label
        )

        card_layout.addLayout(
            self.partition_layout
        )

        layout.addWidget(card)

    def create_partition_widget(self, partition):

        frame = QFrame()
        frame.setObjectName("partitionCard")

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        header = QHBoxLayout()

        title = QLabel(
            str(partition["mountpoint"])
        )

        title.setObjectName("partitionTitle")

        filesystem = QLabel(
            str(partition.get("filesystem") or "N/A")
        )

        filesystem.setObjectName(
            "systemInfoLabel"
        )

        percentage = QLabel("--%")
        percentage.setObjectName("partitionValue")

        header.addWidget(title)
        header.addWidget(filesystem)
        header.addStretch()
        header.addWidget(percentage)

        layout.addLayout(header)

        progress = QProgressBar()
        progress.setObjectName("partitionProgress")
        progress.setRange(0, 1000)
        progress.setValue(0)
        progress.setTextVisible(False)

        layout.addWidget(progress)

        details = QLabel("Waiting for data")
        details.setObjectName("systemInfoLabel")
        details.setWordWrap(True)

        layout.addWidget(details)

        self.partition_layout.addWidget(frame)

        return {
            "frame": frame,
            "title": title,
            "filesystem": filesystem,
            "percentage": percentage,
            "progress": progress,
            "details": details,
        }

    def update_partitions(self, partitions):

        active_keys = {
            (
                str(partition.get("device", "")),
                str(partition["mountpoint"])
            )
            for partition in partitions
        }

        # Remove partitions that no longer exist

        for key in list(self.partition_widgets):

            if key not in active_keys:

                widgets = self.partition_widgets.pop(key)

                frame = widgets["frame"]

                self.partition_layout.removeWidget(frame)
                frame.deleteLater()

        self.empty_label.setText(
            "No partitions available"
        )

        self.empty_label.setVisible(
            not partitions
        )

        # Create or update partition widgets

        for partition in partitions:

            key = (
                str(partition.get("device", "")),
                str(partition["mountpoint"])
            )

            if key not in self.partition_widgets:

                self.partition_widgets[key] = (
                    self.create_partition_widget(partition)
                )

            widgets = self.partition_widgets[key]

            usage = float(
                partition["usage_percent"]
            )

            usage = max(0.0, min(100.0, usage))

            total = partition["total"]
            used = partition["used"]
            free = partition["free"]

            widgets["title"].setText(
                str(partition["mountpoint"])
            )

            widgets["filesystem"].setText(
                str(partition.get("filesystem") or "N/A")
            )

            widgets["percentage"].setText(
                f"{usage:.1f}%"
            )

            widgets["progress"].setValue(
                round(usage * 10)
            )

            widgets["details"].setText(
                f"Used: {self.format_bytes(used)}"
                f" / {self.format_bytes(total)}"
                f"  |  Free: {self.format_bytes(free)}"
            )

    def setup_chart(self, layout):

        self.chart = RealtimeChart(
            title="Disk Read / Write Speed",
            max_points=60,
            y_range=None,
            unit="MiB/s"
        )

        self.chart.add_series(
            "Read", "#4ADE80"
        )

        self.chart.add_series(
            "Write", "#FBBF24"
        )

        self.chart.plot_widget.enableAutoRange(
            axis="y",
            enable=True
        )

        layout.addWidget(self.chart)

    def setup_io_information(self, layout):

        card = QFrame()
        card.setObjectName("systemInfoCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 18)
        card_layout.setSpacing(12)

        title = QLabel("Disk I/O Information")
        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        fields = [
            ("total_capacity", "Total Partition Capacity"),
            ("total_used", "Total Used Space"),
            ("total_free", "Total Free Space"),
            ("partition_count", "Monitored Partitions"),
            ("read_speed", "Current Read Speed"),
            ("write_speed", "Current Write Speed"),
            ("total_read", "Total Data Read"),
            ("total_write", "Total Data Written"),
            ("read_count", "Read Operations"),
            ("write_count", "Write Operations"),
        ]

        for key, name in fields:

            row = QHBoxLayout()

            label = QLabel(name)
            label.setObjectName("systemInfoLabel")

            value = QLabel("--")
            value.setObjectName("systemInfoValue")
            value.setWordWrap(True)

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

    @staticmethod
    def format_speed(value):

        if value is None:
            return "N/A"

        return f"{DiskPage.format_bytes(value)}/s"

    @staticmethod
    def format_count(value):

        if value is None:
            return "N/A"

        return f"{int(value):,}"

    def update_snapshot(self, snapshot):
        """Update disk metrics from a monitoring snapshot."""

        disk = snapshot["disk"]

        partitions = disk.get("partitions") or []
        disk_io = disk.get("io") or {}

        # Calculate combined partition capacity

        total_capacity = sum(
            partition["total"]
            for partition in partitions
        )

        total_used = sum(
            partition["used"]
            for partition in partitions
        )

        total_free = sum(
            partition["free"]
            for partition in partitions
        )

        total_usage = (
            total_used / total_capacity * 100
            if total_capacity > 0
            else 0
        )

        # Capacity card

        self.capacity_card.update_metric(
            value=(
                self.format_bytes(total_capacity)
                if partitions else "N/A"
            ),
            subtitle=(
                f"{len(partitions)} monitored partition(s)"
            )
        )

        # Usage card

        if total_capacity > 0:

            self.usage_card.update_metric(
                value=f"{total_usage:.1f}%",
                subtitle=(
                    f"{self.format_bytes(total_used)} used"
                    f" | {self.format_bytes(total_free)} free"
                ),
                progress=total_usage
            )

        else:

            self.usage_card.update_metric(
                value="N/A",
                subtitle="No partitions available",
                progress=0
            )

        # Disk I/O speeds

        read_speed = disk_io.get("read_speed")
        write_speed = disk_io.get("write_speed")

        self.read_card.set_value(
            self.format_speed(read_speed)
        )

        self.write_card.set_value(
            self.format_speed(write_speed)
        )

        # Update partition cards

        self.update_partitions(partitions)

        # Convert bytes/s to MiB/s for the chart

        self.chart.append_data(
            "Read",
            read_speed / (1024 ** 2)
            if read_speed is not None
            else float("nan")
        )

        self.chart.append_data(
            "Write",
            write_speed / (1024 ** 2)
            if write_speed is not None
            else float("nan")
        )

        # Detailed I/O information

        information = {
            "total_capacity": self.format_bytes(
                total_capacity
            ),
            "total_used": self.format_bytes(total_used),
            "total_free": self.format_bytes(total_free),
            "partition_count": str(len(partitions)),
            "read_speed": self.format_speed(read_speed),
            "write_speed": self.format_speed(write_speed),
            "total_read": self.format_bytes(
                disk_io.get("total_read")
            ),
            "total_write": self.format_bytes(
                disk_io.get("total_write")
            ),
            "read_count": self.format_count(
                disk_io.get("read_count")
            ),
            "write_count": self.format_count(
                disk_io.get("write_count")
            ),
        }

        for key, value in information.items():

            self.info_labels[key].setText(value)
