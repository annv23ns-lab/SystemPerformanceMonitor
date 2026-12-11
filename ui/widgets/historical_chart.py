
import numpy as np
import pyqtgraph as pg

from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QVBoxLayout,
)


class HistoricalChart(QFrame):
    """Reusable historical time-series chart."""

    def __init__(
        self,
        title,
        unit="%",
        y_range=None,
        parent=None
    ):
        super().__init__(parent)

        self.setObjectName("chartCard")

        self.curves = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title_label = QLabel(title)
        title_label.setObjectName("chartTitle")

        layout.addWidget(title_label)

        date_axis = pg.DateAxisItem(
            orientation="bottom"
        )

        self.plot_widget = pg.PlotWidget(
            axisItems={"bottom": date_axis}
        )

        self.plot_widget.setBackground("#162235")
        self.plot_widget.setMinimumHeight(240)

        self.plot_widget.showGrid(
            x=True,
            y=True,
            alpha=0.25
        )

        self.plot_widget.setLabel(
            "left", "Value", units=unit
        )

        self.plot_widget.setLabel(
            "bottom", "Local Time"
        )

        self.plot_widget.setMenuEnabled(False)

        self.plot_widget.addLegend()

        for axis_name in ("left", "bottom"):

            axis = self.plot_widget.getAxis(
                axis_name
            )

            axis.setPen(
                pg.mkPen("#475569")
            )

            axis.setTextPen(
                pg.mkPen("#94A3B8")
            )

            axis.enableAutoSIPrefix(False)

        if y_range is not None:

            self.plot_widget.setYRange(
                y_range[0],
                y_range[1],
                padding=0
            )

        else:

            self.plot_widget.enableAutoRange(
                axis="y",
                enable=True
            )

        layout.addWidget(self.plot_widget)

    def add_series(self, name, color="#60A5FA"):

        if name in self.curves:
            return

        self.curves[name] = self.plot_widget.plot(
            name=name,
            pen=pg.mkPen(color, width=2),
            antialias=True,
            symbol="o",
            symbolSize=3,
            symbolBrush=color,
            symbolPen=None,
        )

    def set_series_data(self, name, timestamps, values):

        if name not in self.curves:

            raise KeyError(
                f"Unknown series: {name}"
            )

        x_values = np.asarray(
            timestamps,
            dtype=float
        )

        y_values = np.asarray(
            values,
            dtype=float
        )

        self.curves[name].setData(
            x_values,
            y_values,
            connect="finite"
        )

    def clear_data(self):

        for curve in self.curves.values():

            curve.setData([], [])

    def fit_time_range(self):

        self.plot_widget.enableAutoRange(
            axis="x",
            enable=True
        )
