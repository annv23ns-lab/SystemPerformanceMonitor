
from PySide6.QtWidgets import (
    QWidget,
    QGridLayout,
    QSizePolicy,
)


class ResponsiveMetricGrid(QWidget):
    """Responsive grid for reusable metric cards."""

    def __init__(
        self,
        cards,
        breakpoint=900,
        spacing=12,
        parent=None,
    ):
        super().__init__(parent)

        self.cards = list(cards)
        self.breakpoint = breakpoint
        self.current_columns = 0

        self.grid = QGridLayout(self)

        self.grid.setContentsMargins(
            0, 0, 0, 0
        )

        self.grid.setSpacing(spacing)

        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred
        )

        self.rebuild_grid(2)

    def rebuild_grid(self, columns):

        if columns == self.current_columns:
            return

        while self.grid.count():

            self.grid.takeAt(0)

        for column in range(4):

            self.grid.setColumnStretch(
                column, 0
            )

        for index, card in enumerate(self.cards):

            row = index // columns
            column = index % columns

            self.grid.addWidget(
                card,
                row,
                column
            )

        for column in range(columns):

            self.grid.setColumnStretch(
                column, 1
            )

        self.current_columns = columns

        self.updateGeometry()

    def resizeEvent(self, event):

        super().resizeEvent(event)

        width = event.size().width()

        columns = (
            4 if width >= self.breakpoint
            else 2
        )

        self.rebuild_grid(columns)
