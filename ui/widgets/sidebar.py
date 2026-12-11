
from PySide6.QtCore import Signal, Qt, QSize
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QButtonGroup,
    QStyle,
)

from config.settings import settings


class Sidebar(QWidget):
    """Application navigation sidebar."""

    page_changed = Signal(int)

    PAGES = [
        "Overview",
        "CPU",
        "Memory",
        "Disk",
        "Network",
        "Processes",
        "History",
        "Alerts",
        "Settings",
    ]

    ICONS = [
        QStyle.StandardPixmap.SP_ComputerIcon,
        QStyle.StandardPixmap.SP_DesktopIcon,
        QStyle.StandardPixmap.SP_DriveHDIcon,
        QStyle.StandardPixmap.SP_DriveHDIcon,
        QStyle.StandardPixmap.SP_DriveNetIcon,
        QStyle.StandardPixmap.SP_FileDialogDetailedView,
        QStyle.StandardPixmap.SP_FileDialogContentsView,
        QStyle.StandardPixmap.SP_MessageBoxWarning,
        QStyle.StandardPixmap.SP_FileDialogInfoView,
    ]

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("sidebar")
        self.setFixedWidth(220)

        self.buttons = []

        self.setup_ui()

    def setup_ui(self):

        layout = QVBoxLayout(self)

        layout.setContentsMargins(16, 24, 16, 16)
        layout.setSpacing(8)

        logo = QLabel("SPM")
        logo.setObjectName("sidebarLogo")

        subtitle = QLabel("Performance Monitor")
        subtitle.setObjectName("sidebarSubtitle")

        layout.addWidget(logo)
        layout.addWidget(subtitle)
        layout.addSpacing(24)

        section = QLabel("WORKSPACE")
        section.setObjectName("sidebarSection")

        layout.addWidget(section)

        self.button_group = QButtonGroup(self)
        self.button_group.setExclusive(True)

        for index, name in enumerate(self.PAGES):

            button = QPushButton(name)

            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setMinimumHeight(44)

            button.setIcon(
                self.style().standardIcon(
                    self.ICONS[index]
                )
            )

            button.setIconSize(QSize(18, 18))

            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )

            self.button_group.addButton(
                button, index
            )

            self.buttons.append(button)

            layout.addWidget(button)

        self.button_group.idClicked.connect(
            self.page_changed.emit
        )

        self.buttons[0].setChecked(True)

        layout.addStretch()

        version = QLabel(
            f"Version {settings.APP_VERSION}"
        )

        version.setObjectName("sidebarVersion")

        layout.addWidget(version)
