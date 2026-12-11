
from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
)

from ui.widgets.metric_card import MetricCard
from ui.widgets.status_indicator import StatusIndicator


class DatabaseStatusCard(QFrame):
    """Display database writer status and statistics."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("systemInfoCard")

        self.info_labels = {}

        self.setup_ui()

    def setup_ui(self):

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            18, 18, 18, 18
        )

        layout.setSpacing(16)

        # Header

        header = QHBoxLayout()

        title = QLabel("Database Persistence")

        title.setObjectName("sectionTitle")

        self.status = StatusIndicator(
            "Not started", "idle"
        )

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.status)

        layout.addLayout(header)

        # Statistics cards

        cards = QGridLayout()
        cards.setSpacing(12)

        self.success_card = MetricCard(
            title="Successful Writes",
            value="0",
            subtitle="Saved snapshots",
            accent_color="#4ADE80",
            show_progress=False
        )

        self.failed_card = MetricCard(
            title="Failed Writes",
            value="0",
            subtitle="Database write failures",
            accent_color="#EF4444",
            show_progress=False
        )

        self.pending_card = MetricCard(
            title="Pending Snapshots",
            value="0",
            subtitle="Waiting in queue",
            accent_color="#60A5FA",
            show_progress=False
        )

        self.dropped_card = MetricCard(
            title="Dropped Snapshots",
            value="0",
            subtitle="Queue overflow",
            accent_color="#FBBF24",
            show_progress=False
        )

        cards.addWidget(self.success_card, 0, 0)
        cards.addWidget(self.failed_card, 0, 1)
        cards.addWidget(self.pending_card, 1, 0)
        cards.addWidget(self.dropped_card, 1, 1)

        cards.setColumnStretch(0, 1)
        cards.setColumnStretch(1, 1)

        layout.addLayout(cards)

        # Additional information

        fields = [
            ("submitted_snapshots", "Submitted Snapshots"),
            ("last_snapshot_id", "Last Snapshot ID"),
            ("last_write_time_ms", "Last Write Time"),
            ("average_write_time_ms", "Average Write Time"),
            ("interval", "Database Interval"),
            ("queue_capacity", "Queue Capacity"),
            ("is_running", "Writer Running"),
            ("last_error", "Last Error"),
        ]

        for key, name in fields:

            row = QHBoxLayout()

            label = QLabel(name)
            label.setObjectName("systemInfoLabel")

            value = QLabel("--")
            value.setObjectName("systemInfoValue")

            value.setWordWrap(True)

            value.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )

            value.setTextFormat(
                Qt.TextFormat.PlainText
            )

            self.info_labels[key] = value

            row.addWidget(label)
            row.addStretch()
            row.addWidget(value, 1)

            layout.addLayout(row)

    def update_statistics(self, stats):

        self.success_card.set_value(
            stats.get("successful_writes", 0)
        )

        self.failed_card.set_value(
            stats.get("failed_writes", 0)
        )

        pending = stats.get(
            "pending_snapshots", 0
        )

        capacity = stats.get(
            "queue_capacity", 20
        )

        self.pending_card.update_metric(
            value=pending,
            subtitle=(
                f"{pending} / {capacity} queue slots"
            )
        )

        self.dropped_card.set_value(
            stats.get("dropped_snapshots", 0)
        )

        snapshot_id = stats.get(
            "last_snapshot_id"
        )

        information = {
            "submitted_snapshots": str(
                stats.get("submitted_snapshots", 0)
            ),

            "last_snapshot_id": (
                str(snapshot_id)
                if snapshot_id is not None
                else "--"
            ),

            "last_write_time_ms": (
                f'{stats.get("last_write_time_ms", 0):.2f} ms'
            ),

            "average_write_time_ms": (
                f'{stats.get("average_write_time_ms", 0):.2f} ms'
            ),

            "interval": (
                f'{stats.get("interval", 5):g} seconds'
            ),

            "queue_capacity": str(capacity),

            "is_running": (
                "Yes"
                if stats.get("is_running", False)
                else "No"
            ),

            "last_error": (
                str(stats["last_error"])
                if stats.get("last_error")
                else "None"
            ),
        }

        for key, value in information.items():

            self.info_labels[key].setText(value)

    def set_status(self, text, state="idle"):

        self.status.set_status(
            text, state
        )
