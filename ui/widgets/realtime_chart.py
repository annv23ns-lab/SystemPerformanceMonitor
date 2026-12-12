
from collections import deque

import numpy as np
import pyqtgraph as pg

from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QVBoxLayout,
)


class RealtimeChart(QFrame):
    """Optimized reusable realtime chart widget."""

    def __init__(
        self,
        title,
        max_points=60,
        y_range=(0, 100),
        unit="%",
        parent=None
    ):
        super().__init__(parent)

        if max_points < 2:
            raise ValueError(
                "max_points must be at least 2"
            )

        self.setObjectName("chartCard")

        self.max_points = max_points

        self.series = {}
        self.curves = {}

        # Preallocate X-axis coordinates.
        self.x_values = np.arange(
            -(max_points - 1),
            1,
            dtype=float
        )

        self.setup_ui(
            title,
            y_range,
            unit
        )

    def setup_ui(self, title, y_range, unit):

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            16, 16, 16, 16
        )

        layout.setSpacing(12)

        title_label = QLabel(title)
        title_label.setObjectName("chartTitle")

        layout.addWidget(title_label)

        self.plot_widget = pg.PlotWidget()

        self.plot_widget.setBackground("#162235")
        self.plot_widget.setMinimumHeight(220)

        self.plot_widget.showGrid(
            x=True,
            y=True,
            alpha=0.15
        )

        self.plot_widget.setMouseEnabled(
            x=False,
            y=False
        )

        self.plot_widget.setMenuEnabled(False)
        self.plot_widget.hideButtons()

        self.plot_widget.setLabel(
            "left",
            "Value",
            units=unit
        )

        self.plot_widget.setLabel(
            "bottom",
            "Samples"
        )

        self.plot_widget.setXRange(
            -(self.max_points - 1),
            0,
            padding=0
        )

        if y_range is not None:

            self.plot_widget.setYRange(
                y_range[0],
                y_range[1],
                padding=0
            )

        for axis_name in ("left", "bottom"):

            axis = self.plot_widget.getAxis(
                axis_name
            )

            axis.enableAutoSIPrefix(False)

            axis.setPen(
                pg.mkPen("#334155")
            )

            axis.setTextPen(
                pg.mkPen("#94A3B8")
            )

        self.plot_widget.addLegend()

        layout.addWidget(self.plot_widget)

    def add_series(
        self,
        name,
        color="#60A5FA"
    ):
        """Create a new chart series."""

        if name in self.series:
            return

        self.series[name] = deque(
            maxlen=self.max_points
        )

        self.curves[name] = self.plot_widget.plot(
            name=name,
            pen=pg.mkPen(
                color=color,
                width=1
            ),
            antialias=False,
            connect="finite"
        )

    def append_data(self, name, value):
        """Append one sample to a series."""

        if name not in self.series:

            raise KeyError(
                f"Unknown series: {name}"
            )

        self.series[name].append(
            float(value)
        )

        self.refresh_series(name)

    def refresh_series(self, name):
        """Render a series using cached X coordinates."""

        values = np.asarray(
            self.series[name],
            dtype=float
        )

        if values.size == 0:

            self.curves[name].setData([], [])
            return

        x_values = self.x_values[
            -values.size:
        ]

        self.curves[name].setData(
            x_values,
            values
        )

    def clear_data(self):

        for name in self.series:

            self.series[name].clear()

            self.curves[name].setData([], [])
