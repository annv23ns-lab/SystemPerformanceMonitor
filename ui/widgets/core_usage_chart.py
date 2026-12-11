
from collections import deque

import numpy as np
import pyqtgraph as pg

from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
)


class CoreUsageChart(QFrame):
    """Compact chart for a logical CPU processor."""

    def __init__(
        self,
        core_index,
        max_points=60,
        parent=None
    ):
        super().__init__(parent)

        self.setObjectName("coreChartCard")

        self.core_index = core_index
        self.max_points = max_points

        self.values = deque(
            maxlen=max_points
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

        self.curve = self.plot_widget.plot(
            pen=pg.mkPen(
                "#60A5FA",
                width=1.5
            ),
            fillLevel=0,
            brush=pg.mkBrush(
                96, 165, 250, 30
            )
        )

        layout.addWidget(
            self.plot_widget
        )

    def update_usage(self, usage):

        usage = max(
            0.0,
            min(100.0, float(usage))
        )

        self.values.append(usage)

        self.value_label.setText(
            f"{usage:.1f}%"
        )

        y_values = np.asarray(
            self.values,
            dtype=float
        )

        x_values = np.arange(
            -len(y_values) + 1,
            1
        )

        self.curve.setData(
            x_values,
            y_values
        )

    def clear_data(self):

        self.values.clear()

        self.value_label.setText("--%")

        self.curve.setData([], [])
