
from collections import deque
import math

import numpy as np
import pyqtgraph as pg

from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
)


class CoreUsageChart(QFrame):
    """Optimized chart for a logical CPU processor."""

    def __init__(
        self,
        core_index,
        max_points=60,
        parent=None
    ):
        super().__init__(parent)

        if max_points < 2:
            raise ValueError(
                "max_points must be at least 2"
            )

        self.setObjectName("coreChartCard")

        self.core_index = core_index
        self.max_points = max_points

        self.values = deque(
            maxlen=max_points
        )

        # Cache X-axis coordinates.
        self.x_values = np.arange(
            -(max_points - 1),
            1,
            dtype=float
        )

        self.setup_ui()

    def setup_ui(self):

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            10, 10, 10, 10
        )

        layout.setSpacing(8)

        header = QHBoxLayout()

        title = QLabel(
            f"CPU {self.core_index}"
        )

        title.setObjectName(
            "coreChartTitle"
        )

        self.value_label = QLabel("--%")

        self.value_label.setObjectName(
            "coreChartValue"
        )

        header.addWidget(title)
        header.addStretch()

        header.addWidget(
            self.value_label
        )

        layout.addLayout(header)

        self.plot_widget = pg.PlotWidget()

        self.plot_widget.setBackground(
            "#162235"
        )

        self.plot_widget.setFixedHeight(85)

        self.plot_widget.setMouseEnabled(
            x=False,
            y=False
        )

        self.plot_widget.setMenuEnabled(False)

        self.plot_widget.hideButtons()

        self.plot_widget.hideAxis("left")
        self.plot_widget.hideAxis("bottom")

        self.plot_widget.setYRange(
            0, 100, padding=0
        )

        self.plot_widget.setXRange(
            -(self.max_points - 1),
            0,
            padding=0
        )

        # Lightweight line rendering.
        # Area fill and antialiasing are disabled.

        self.curve = self.plot_widget.plot(
            pen=pg.mkPen(
                "#60A5FA",
                width=1
            ),
            antialias=False,
            connect="finite"
        )

        layout.addWidget(
            self.plot_widget
        )

    def update_usage(self, usage):

        usage = float(usage)

        if math.isfinite(usage):

            usage = max(
                0.0,
                min(100.0, usage)
            )

            text = f"{usage:.1f}%"

        else:

            usage = math.nan
            text = "N/A"

        self.values.append(usage)

        # Avoid unnecessary QLabel updates.
        if self.value_label.text() != text:

            self.value_label.setText(text)

        self.refresh_chart()

    def refresh_chart(self):
        """Render the current core history."""

        y_values = np.asarray(
            self.values,
            dtype=float
        )

        if y_values.size == 0:

            self.curve.setData([], [])
            return

        x_values = self.x_values[
            -y_values.size:
        ]

        self.curve.setData(
            x_values,
            y_values
        )

    def clear_data(self):

        self.values.clear()

        self.value_label.setText("--%")

        self.curve.setData([], [])
