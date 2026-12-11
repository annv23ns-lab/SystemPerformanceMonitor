
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QVBoxLayout,
    QFrame,
)


class PlaceholderPage(QWidget):
    """Temporary page for upcoming dashboard features."""

    def __init__(self, title, description="", parent=None):
        super().__init__(parent)

        self.title = title
        self.description = description

        self.setup_ui()

    def setup_ui(self):

        layout = QVBoxLayout(self)

        layout.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setObjectName("placeholderCard")

        card_layout = QVBoxLayout(card)

        card_layout.setContentsMargins(
            32, 32, 32, 32
        )

        card_layout.setSpacing(16)

        title = QLabel(self.title)
        title.setObjectName("pageTitle")

        title.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        description = QLabel(self.description)

        description.setObjectName(
            "pageDescription"
        )

        description.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        description.setWordWrap(True)

        message = QLabel("Under Development")
        message.setObjectName("developmentLabel")

        message.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        card_layout.addStretch()
        card_layout.addWidget(title)
        card_layout.addWidget(description)
        card_layout.addWidget(message)
        card_layout.addStretch()

        layout.addWidget(card)
