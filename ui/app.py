
import sys

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMessageBox

from config.settings import settings
from config.runtime_paths import theme_path
from config.app_logging import LOGGER, configure_app_logging, close_app_logging
from ui.main_window import MainWindow


THEME_PATH = theme_path()


def load_theme(app):
    """Load the application stylesheet."""

    try:
        stylesheet = THEME_PATH.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        LOGGER.warning("Theme unavailable; using the default Qt appearance.")
        return False
    app.setStyleSheet(stylesheet)
    return True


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

    log_file = configure_app_logging()
    try:
        LOGGER.info("Application started | version=%s", settings.APP_VERSION)
        app = create_application()
        if log_file is None:
            QMessageBox.warning(None, "Logging unavailable",
                                "Cannot open the application log file. Monitoring can continue.")
        window = MainWindow()
        window.show()
        code = app.exec()
        LOGGER.info("Application exited | code=%s", code)
        return code
    except Exception:
        LOGGER.error("Application startup or event loop failed")
        raise
    finally:
        close_app_logging()


if __name__ == "__main__":
    sys.exit(main())
