
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QHBoxLayout,
)


class StatusIndicator(QWidget):
    """Reusable application status indicator."""

    STATES = {
        "success": "#4ADE80",
        "warning": "#FBBF24",
        "error": "#EF4444",
        "info": "#60A5FA",
        "idle": "#94A3B8",
    }

    def __init__(
        self,
        text="Idle",
        state="idle",
        parent=None
    ):
        super().__init__(parent)

        layout = QHBoxLayout(self)

        layout.setContentsMargins(
            0, 0, 0, 0
        )

        layout.setSpacing(8)

        self.dot = QLabel()

        self.dot.setFixedSize(10, 10)

        self.text_label = QLabel()

        layout.addWidget(self.dot)

        layout.addWidget(self.text_label)

        layout.addStretch()

        self.set_status(text, state)

    def set_status(self, text, state="idle"):

        color = self.STATES.get(
            state,
            self.STATES["idle"]
        )

        self.dot.setStyleSheet(
            f"""
            background-color: {color};
            border-radius: 5px;
            """
        )

        self.text_label.setText(text)

        self.text_label.setStyleSheet(
            f"color: {color};"
        )
