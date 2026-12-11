
import sys

from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from config.settings import settings
from ui.main_window import MainWindow


THEME_PATH = (
    Path(__file__).resolve().parent
    / "themes"
    / "dark.qss"
)


def load_theme(app):
    """Load the application stylesheet."""

    stylesheet = THEME_PATH.read_text(
        encoding="utf-8"
    )

    app.setStyleSheet(stylesheet)


def create_application():
    """Create and configure the Qt application."""

    app = QApplication(sys.argv)

    app.setApplicationName(
        "System Performance Monitor"
    )

    app.setApplicationVersion(
        settings.APP_VERSION
    )

    app.setOrganizationName(
        "SystemPerformanceMonitor"
    )

    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))

    load_theme(app)

    return app


def main():
    """Launch the desktop application."""

    app = create_application()

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
