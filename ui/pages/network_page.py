from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QScrollArea,
)

from ui.widgets.metric_card import MetricCard
from ui.widgets.responsive_metric_grid import ResponsiveMetricGrid
from ui.widgets.realtime_chart import RealtimeChart
from ui.widgets.status_indicator import StatusIndicator


class NetworkPage(QWidget):
    """Detailed network monitoring dashboard."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.interface_widgets = {}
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
        self.setup_chart(content_layout)
        self.setup_interfaces(content_layout)
        self.setup_network_information(content_layout)

        content_layout.addStretch()

        scroll_area.setWidget(content)
        layout.addWidget(scroll_area)

    def setup_metric_cards(self, layout):

        self.download_card = MetricCard(
            title="Download Speed",
            value="--",
            subtitle="Current incoming traffic",
            accent_color="#2DD4BF",
            show_progress=False
        )

        self.upload_card = MetricCard(
            title="Upload Speed",
            value="--",
            subtitle="Current outgoing traffic",
            accent_color="#60A5FA",
            show_progress=False
        )

        self.received_card = MetricCard(
            title="Total Received",
            value="--",
            subtitle="Cumulative received data",
            accent_color="#4ADE80",
            show_progress=False
        )

        self.sent_card = MetricCard(
            title="Total Sent",
            value="--",
            subtitle="Cumulative sent data",
            accent_color="#C084FC",
            show_progress=False
        )

        self.metric_grid = ResponsiveMetricGrid(
            cards=[
                self.download_card,
                self.upload_card,
                self.received_card,
                self.sent_card,
            ],
            breakpoint=900,
            spacing=12,
        )

        layout.addWidget(self.metric_grid)

    def setup_chart(self, layout):

        self.chart = RealtimeChart(
            title="Network Traffic",
            max_points=60,
            y_range=None,
            unit="MiB/s"
        )

        self.chart.add_series(
            "Download", "#2DD4BF"
        )

        self.chart.add_series(
            "Upload", "#60A5FA"
        )

        self.chart.plot_widget.enableAutoRange(
            axis="y",
            enable=True
        )

        layout.addWidget(self.chart)

    def setup_interfaces(self, layout):

        card = QFrame()
        card.setObjectName("systemInfoCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 18)
        card_layout.setSpacing(16)

        title = QLabel("Network Interfaces")
        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        self.interface_layout = QVBoxLayout()
        self.interface_layout.setSpacing(12)

        self.empty_label = QLabel(
            "Waiting for interface information"
        )

        self.empty_label.setObjectName(
            "systemInfoLabel"
        )

        self.interface_layout.addWidget(
            self.empty_label
        )

        card_layout.addLayout(
            self.interface_layout
        )

        layout.addWidget(card)

    def create_interface_widget(self, name):

        frame = QFrame()
        frame.setObjectName("interfaceCard")

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        header = QHBoxLayout()

        title = QLabel(name)
        title.setObjectName("interfaceTitle")

        status = StatusIndicator(
            "Unknown", "idle"
        )

        header.addWidget(title)
        header.addStretch()
        header.addWidget(status)

        layout.addLayout(header)

        labels = {}

        fields = [
            ("ipv4", "IPv4 Address"),
            ("ipv6", "IPv6 Address"),
            ("mac", "MAC Address"),
            ("speed", "Link Speed"),
            ("mtu", "MTU"),
        ]

        for key, text in fields:

            row = QHBoxLayout()

            label = QLabel(text)
            label.setObjectName("systemInfoLabel")

            value = QLabel("--")
            value.setObjectName("systemInfoValue")

            value.setWordWrap(True)

            value.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )

            labels[key] = value

            row.addWidget(label)
            row.addStretch()
            row.addWidget(value, 1)

            layout.addLayout(row)

        self.interface_layout.addWidget(frame)

        return {
            "frame": frame,
            "title": title,
            "status": status,
            "labels": labels,
        }

    @staticmethod
    def normalize_interfaces(interfaces):
        """Support dictionary and list interface formats."""

        if isinstance(interfaces, dict):

            return [
                {"name": name, **data}
                for name, data in interfaces.items()
                if isinstance(data, dict)
            ]

        if isinstance(interfaces, list):

            return [
                item for item in interfaces
                if isinstance(item, dict)
            ]

        return []

    @staticmethod
    def interface_is_up(interface):

        status = interface.get(
            "is_up",
            interface.get(
                "isup",
                interface.get("status")
            )
        )

        if isinstance(status, bool):
            return status

        if isinstance(status, str):

            status = status.lower()

            if status in ("up", "active", "true"):
                return True

            if status in ("down", "inactive", "false"):
                return False

        return None

    @staticmethod
    def format_address(value):

        if value is None:
            return "N/A"

        if isinstance(value, (list, tuple)):

            return ", ".join(
                str(item) for item in value
                if item
            ) or "N/A"

        return str(value) if value else "N/A"

    def extract_addresses(self, interface):

        result = {
            "ipv4": interface.get("ipv4"),
            "ipv6": interface.get("ipv6"),
            "mac": interface.get(
                "mac",
                interface.get("mac_address")
            ),
        }

        addresses = interface.get("addresses") or []

        if isinstance(addresses, dict):

            for key in result:

                if not result[key]:
                    result[key] = addresses.get(key)

        elif isinstance(addresses, list):

            collected = {
                "ipv4": [],
                "ipv6": [],
                "mac": [],
            }

            for item in addresses:

                if not isinstance(item, dict):
                    continue

                family = str(
                    item.get(
                        "family",
                        item.get("type", "")
                    )
                ).upper()

                address = item.get("address")

                if not address:
                    continue

                if family in ("AF_INET", "IPV4", "2"):
                    collected["ipv4"].append(address)

                elif family in (
                    "AF_INET6", "IPV6", "23", "10"
                ):
                    collected["ipv6"].append(address)

                elif family in (
                    "AF_LINK", "AF_PACKET", "MAC"
                ):
                    collected["mac"].append(address)

            for key in result:

                if not result[key]:
                    result[key] = collected[key]

        return result

    def update_interfaces(self, interfaces):

        interfaces = self.normalize_interfaces(
            interfaces
        )

        active_names = {
            str(interface.get("name", f"Interface {index}"))
            for index, interface in enumerate(interfaces)
        }

        for name in list(self.interface_widgets):

            if name not in active_names:

                widgets = self.interface_widgets.pop(name)

                frame = widgets["frame"]

                self.interface_layout.removeWidget(frame)
                frame.deleteLater()

        self.empty_label.setText(
            "No network interfaces available"
        )

        self.empty_label.setVisible(
            not interfaces
        )

        active_count = 0

        for index, interface in enumerate(interfaces):

            name = str(
                interface.get("name", f"Interface {index}")
            )

            if name not in self.interface_widgets:

                self.interface_widgets[name] = (
                    self.create_interface_widget(name)
                )

            widgets = self.interface_widgets[name]

            is_up = self.interface_is_up(interface)

            if is_up is True:

                active_count += 1

                widgets["status"].set_status(
                    "UP", "success"
                )

            elif is_up is False:

                widgets["status"].set_status(
                    "DOWN", "error"
                )

            else:

                widgets["status"].set_status(
                    "Unknown", "idle"
                )

            addresses = self.extract_addresses(
                interface
            )

            speed = interface.get(
                "speed",
                interface.get("speed_mbps")
            )

            mtu = interface.get("mtu")

            speed_text = (
                f"{speed} Mbps"
                if isinstance(speed, (int, float))
                and speed > 0
                else "N/A"
            )

            information = {
                "ipv4": self.format_address(
                    addresses["ipv4"]
                ),
                "ipv6": self.format_address(
                    addresses["ipv6"]
                ),
                "mac": self.format_address(
                    addresses["mac"]
                ),
                "speed": speed_text,
                "mtu": (
                    str(mtu) if mtu is not None
                    else "N/A"
                ),
            }

            for key, value in information.items():

                widgets["labels"][key].setText(value)

        return active_count, len(interfaces)

    def setup_network_information(self, layout):

        card = QFrame()
        card.setObjectName("systemInfoCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 18)
        card_layout.setSpacing(12)

        title = QLabel("Network I/O Information")
        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        fields = [
            ("download_speed", "Current Download Speed"),
            ("upload_speed", "Current Upload Speed"),
            ("total_received", "Total Data Received"),
            ("total_sent", "Total Data Sent"),
            ("packets_received", "Packets Received"),
            ("packets_sent", "Packets Sent"),
            ("interface_count", "Total Interfaces"),
            ("active_interfaces", "Active Interfaces"),
        ]

        for key, text in fields:

            row = QHBoxLayout()

            label = QLabel(text)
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

    @staticmethod
    def format_speed(value):

        if value is None:
            return "N/A"

        return f"{NetworkPage.format_bytes(value)}/s"

    @staticmethod
    def format_count(value):

        if value is None:
            return "N/A"

        return f"{int(value):,}"

    def update_snapshot(self, snapshot):
        """Update network metrics from a system snapshot."""

        network = snapshot["network"]

        network_io = network.get("io") or {}

        interfaces = network.get("interfaces") or []

        download = network_io.get("download_speed")
        upload = network_io.get("upload_speed")

        received = network_io.get("total_received")
        sent = network_io.get("total_sent")

        # Metric cards

        self.download_card.set_value(
            self.format_speed(download)
        )

        self.upload_card.set_value(
            self.format_speed(upload)
        )

        self.received_card.set_value(
            self.format_bytes(received)
        )

        self.sent_card.set_value(
            self.format_bytes(sent)
        )

        # Realtime network chart

        self.chart.append_data(
            "Download",
            download / (1024 ** 2)
            if download is not None
            else float("nan")
        )

        self.chart.append_data(
            "Upload",
            upload / (1024 ** 2)
            if upload is not None
            else float("nan")
        )

        # Network interfaces

        active_count, interface_count = (
            self.update_interfaces(interfaces)
        )

        # Detailed network statistics

        information = {
            "download_speed": self.format_speed(download),
            "upload_speed": self.format_speed(upload),
            "total_received": self.format_bytes(received),
            "total_sent": self.format_bytes(sent),
            "packets_received": self.format_count(
                network_io.get("packets_received")
            ),
            "packets_sent": self.format_count(
                network_io.get("packets_sent")
            ),
            "interface_count": str(interface_count),
            "active_interfaces": str(active_count),
        }

        for key, value in information.items():

            self.info_labels[key].setText(value)
