from config.app_logging import LOGGER

from PySide6.QtCore import Slot, QTimer

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QStackedWidget,
    QFrame,
    QPushButton,
)

from config.settings import settings
from config.alert_settings import load_alert_settings

from ui.widgets.sidebar import Sidebar
from ui.widgets.chart_history import ChartHistory

from ui.pages.overview_page import OverviewPage
from ui.pages.cpu_page import CPUPage
from ui.pages.memory_page import MemoryPage
from ui.pages.disk_page import DiskPage
from ui.pages.network_page import NetworkPage
from ui.pages.process_page import ProcessPage
from ui.pages.history_page import HistoryPage
from ui.pages.alerts_page import AlertsPage
from ui.pages.settings_page import SettingsPage
from ui.pages.report_dialog import ReportDialog

from ui.controllers.monitoring_controller import (
    MonitoringController
)


class MainWindow(QMainWindow):
    """Main window of System Performance Monitor."""

    PAGE_DESCRIPTIONS = [
        "Realtime system performance overview.",
        "CPU utilization, frequency and per-core usage.",
        "RAM and swap memory monitoring.",
        "Disk partitions, capacity and I/O activity.",
        "Network traffic and interface monitoring.",
        "Running processes and resource utilization.",
        "Historical monitoring data and charts.",
        "Resource thresholds and system alerts.",
        "Application preferences and configuration.",
    ]

    def __init__(self):

        super().__init__()

        self.chart_history = ChartHistory(settings.CHART_MAX_POINTS)
        self.latest_snapshot = None
        self.latest_database_statistics = {}

        self._closing = False
        self._display_error = False

        self.alert_settings = load_alert_settings()

        self.setup_window()
        self.setup_ui()
        self.setup_status_bar()
        self.setup_monitoring()

    def setup_window(self):

        self.setWindowTitle(
            f"System Performance Monitor - "
            f"v{settings.APP_VERSION}"
        )

        self.resize(1280, 800)
        self.setMinimumSize(1024, 640)

    def setup_ui(self):

        central_widget = QWidget()

        main_layout = QHBoxLayout(
            central_widget
        )

        main_layout.setContentsMargins(
            0, 0, 0, 0
        )

        main_layout.setSpacing(0)

        # Sidebar

        self.sidebar = Sidebar()

        main_layout.addWidget(self.sidebar)

        # Main content

        content = QWidget()

        content_layout = QVBoxLayout(content)

        content_layout.setContentsMargins(
            24, 24, 24, 24
        )

        content_layout.setSpacing(16)

        # Header

        self.page_title = QLabel("Overview")
        self.page_title.setObjectName("headerTitle")

        self.page_subtitle = QLabel(
            "System Performance Monitor"
        )

        self.page_subtitle.setObjectName(
            "headerSubtitle"
        )

        content_layout.addWidget(self.page_title)
        content_layout.addWidget(self.page_subtitle)

        divider = QFrame()

        divider.setObjectName("headerDivider")
        divider.setFixedHeight(1)

        content_layout.addWidget(divider)

        self.report_button = QPushButton("Generate performance report...")
        self.report_button.clicked.connect(self.open_performance_report)
        content_layout.addWidget(self.report_button)
        self.report_dialog = ReportDialog(self)
        self.report_dialog.worker.finished.connect(self.on_history_finished)

        self.analytics_dialog = None  # lazy import and creation
        self.analytics_button = QPushButton("Open Analytics Dashboard...")
        self.analytics_button.clicked.connect(self.open_academic_analytics)
        content_layout.addWidget(self.analytics_button)

        self.remote_dialog = None
        self.remote_button = QPushButton("Open Remote Monitoring...")
        self.remote_button.clicked.connect(self.open_remote_monitoring)
        content_layout.addWidget(self.remote_button)

        # Page container

        self.stacked_widget = QStackedWidget()

        self.overview_page = OverviewPage()
        self.cpu_page = CPUPage()
        self.memory_page = MemoryPage()
        self.disk_page = DiskPage()
        self.network_page = NetworkPage()
        self.process_page = ProcessPage()
        self.history_page = HistoryPage()

        self.realtime_pages = [
            ("Overview", self.overview_page),
            ("CPU", self.cpu_page),
            ("Memory", self.memory_page),
            ("Disk", self.disk_page),
            ("Network", self.network_page),
            ("Processes", self.process_page),
        ]

        for _, page in self.realtime_pages:

            self.stacked_widget.addWidget(
                page
            )

        self.stacked_widget.addWidget(
            self.history_page
        )

        self.history_page.controller.finished.connect(
            self.on_history_finished
        )

        self.alerts_page = AlertsPage()
        self.stacked_widget.addWidget(self.alerts_page)
        self.alerts_page.controller.finished.connect(self.on_history_finished)

        self.settings_page = SettingsPage(self.alert_settings)
        self.stacked_widget.addWidget(self.settings_page)

        content_layout.addWidget(
            self.stacked_widget, 1
        )

        main_layout.addWidget(content, 1)

        self.setCentralWidget(central_widget)

        # Navigation

        self.sidebar.page_changed.connect(
            self.change_page
        )

        self.change_page(0)

    @Slot(int)
    def change_page(self, index):

        if self._closing:
            return

        if not 0 <= index < self.stacked_widget.count():
            return

        previous_index = self.stacked_widget.currentIndex()
        self.stacked_widget.setCurrentIndex(index)

        self.sidebar.buttons[index].setChecked(True)

        self.page_title.setText(
            Sidebar.PAGES[index]
        )

        self.page_subtitle.setText(
            self.PAGE_DESCRIPTIONS[index]
        )

        self.report_button.setVisible(index == 6)
        self.analytics_button.setVisible(index == 6)
        self.remote_button.setVisible(index == 4)

        if index == 6:

            self.history_page.ensure_systems_loaded()

        if (index != previous_index
                and self.latest_snapshot is not None):
            self.refresh_active_page(restore_history=True)

    @Slot()
    def open_remote_monitoring(self):
        if self._closing:
            return
        if self.remote_dialog is None:
            from ui.pages.remote_monitoring_dialog import RemoteMonitoringDialog
            self.remote_dialog = RemoteMonitoringDialog(self)
            self.remote_dialog.receiver_finished.connect(self.on_history_finished)
        self.remote_dialog.show()
        self.remote_dialog.raise_()
        self.remote_dialog.activateWindow()

    @Slot()
    def open_academic_analytics(self):
        if self._closing:
            return
        dialog = self.analytics_dialog
        if dialog is not None and (dialog.isVisible() or dialog.is_busy()):
            dialog.raise_()
            dialog.activateWindow()
            return
        page = self.history_page
        if page.is_busy():
            self.statusBar().showMessage("Finish the History query before starting analytics.", 5000)
            return
        system_id = page.system_selector.currentData()
        if system_id is None:
            self.statusBar().showMessage("Select a system in History first.", 5000)
            return
        page.apply_time_range()
        start = page.to_utc_datetime(page.start_input.dateTime())
        end = page.to_utc_datetime(page.end_input.dateTime())
        if not 0 < (end - start).total_seconds() <= 604800:
            self.statusBar().showMessage("Analytics range must be positive and at most seven days.", 5000)
            return
        if dialog is None:
            from ui.pages.academic_analytics_dialog import AcademicAnalyticsDialog
            dialog = AcademicAnalyticsDialog(self)
            self.analytics_dialog = dialog
            dialog.worker.finished.connect(self.on_history_finished)
        dialog.open_analysis(system_id, start, end)

    @Slot()
    def open_performance_report(self):
        if self._closing:
            return
        if self.report_dialog.isVisible() or self.report_dialog.is_busy():
            self.report_dialog.raise_()
            self.report_dialog.activateWindow()
            return
        page = self.history_page
        if page.is_busy():
            self.statusBar().showMessage("Finish the History query before generating a report.", 5000)
            return
        system_id = page.system_selector.currentData()
        if system_id is None:
            self.statusBar().showMessage("Select a system in History first.", 5000)
            return
        page.apply_time_range()
        start = page.to_utc_datetime(page.start_input.dateTime())
        end = page.to_utc_datetime(page.end_input.dateTime())
        if not 0 < (end - start).total_seconds() <= 604800:
            self.statusBar().showMessage("Report range must be positive and at most seven days.", 5000)
            return
        self.report_dialog.open_report(system_id, start, end)

    def setup_status_bar(self):

        self.statusBar().showMessage(
            "Application ready"
        )

        version = QLabel(
            f"v{settings.APP_VERSION}"
        )

        version.setObjectName("statusVersion")

        self.statusBar().addPermanentWidget(
            version
        )

    def setup_monitoring(self):

        self.monitoring_controller = (
            MonitoringController(self, alert_rules=self.alert_settings.rules)
        )

        self.monitoring_controller.snapshot_ready.connect(
            self.on_snapshot_ready
        )

        self.monitoring_controller.status_changed.connect(
            self.on_monitoring_status
        )

        self.monitoring_controller.error_occurred.connect(
            self.on_monitoring_error
        )

        self.monitoring_controller.database_statistics.connect(
            self.on_database_statistics
        )

        self.monitoring_controller.database_status_changed.connect(
            self.on_database_status
        )

        self.monitoring_controller.finished.connect(
            self.on_monitoring_finished
        )

        self.overview_page.set_monitoring_status(
            "Initializing", "info"
        )

        self.overview_page.set_database_status(
            "Initializing", "info"
        )

        self.monitoring_controller.alert_events_ready.connect(self.alerts_page.add_events)
        self.monitoring_controller.active_alerts_ready.connect(self.alerts_page.set_active_alerts)
        self.monitoring_controller.alert_statistics.connect(self.alerts_page.set_statistics)
        self.monitoring_controller.alert_error.connect(self.alerts_page.set_error)

        self.monitoring_controller.start()

    @Slot(dict)
    def on_snapshot_ready(self, snapshot):

        if self._closing:
            return

        self.latest_snapshot = snapshot

        try:
            self.chart_history.append(snapshot)
        except Exception as error:
            self.report_display_error(f"Chart history: {error}")
            return

        self.refresh_active_page()

    def refresh_active_page(self, restore_history=False):
        """Update only the selected realtime dashboard."""
        index = self.stacked_widget.currentIndex()
        self._display_error = False

        if 0 <= index < len(self.realtime_pages):
            page_name, page = self.realtime_pages[index]
            try:
                previous_core_count = (
                    len(self.cpu_page.core_charts) if index == 1 else None
                )
                page.update_snapshot(self.latest_snapshot)
                cores_changed = (
                    index == 1
                    and previous_core_count != len(self.cpu_page.core_charts)
                )
                if restore_history or cores_changed:
                    self.chart_history.restore(page_name, page)
            except Exception as error:
                self.report_display_error(f"{page_name}: {error}")
                return

        self.update_status_bar()

    def report_display_error(self, message):
        self._display_error = True
        self.overview_page.set_monitoring_status("Display error", "error")
        self.on_monitoring_error(message)

    def update_status_bar(self):

        if self._closing or self._display_error:
            return

        collection_time = (
            self.latest_snapshot or {}
        ).get(
            "collection_time_ms", 0
        )

        stats = self.latest_database_statistics

        saved = stats.get(
            "successful_writes", 0
        )

        failed = stats.get(
            "failed_writes", 0
        )

        pending = stats.get(
            "pending_snapshots", 0
        )

        dropped = stats.get(
            "dropped_snapshots", 0
        )

        self.statusBar().showMessage(
            f"Monitoring active | "
            f"Collection: {collection_time:.2f} ms | "
            f"DB Saved: {saved} | "
            f"Failed: {failed} | "
            f"Pending: {pending} | "
            f"Dropped: {dropped}"
        )

    @Slot(dict)
    def on_database_statistics(self, stats):

        self.latest_database_statistics = stats

        self.overview_page.update_database_statistics(
            stats
        )

        if not self._closing:

            self.update_status_bar()

    @Slot(str, str)
    def on_database_status(self, text, state):

        self.overview_page.set_database_status(
            text, state
        )

    @Slot(str, str)
    def on_monitoring_status(self, text, state):

        if self._closing:
            return

        if self._display_error and state == "success":
            return

        self.overview_page.set_monitoring_status(
            text, state
        )

    @Slot(str)
    def on_monitoring_error(self, message):

        LOGGER.warning("Monitoring error; see application status")

        if not self._closing:

            self.statusBar().showMessage(
                message, 5000
            )

    @Slot()
    def on_monitoring_finished(self):

        if self._closing:

            self.check_shutdown()

        else:

            self.overview_page.set_monitoring_status(
                "Stopped", "idle"
            )

            self.statusBar().showMessage(
                "Monitoring stopped"
            )

    @Slot()
    def on_history_finished(self):

        if self._closing:

            self.check_shutdown()

    def check_shutdown(self):

        monitoring_running = (
            self.monitoring_controller.isRunning()
        )

        history_running = (
            self.history_page.is_busy() or self.alerts_page.is_busy() or self.report_dialog.is_busy()
            or (self.analytics_dialog is not None and self.analytics_dialog.is_busy())
            or (self.remote_dialog is not None and self.remote_dialog.is_busy())
        )

        if not monitoring_running and not history_running:

            QTimer.singleShot(
                0, self.close
            )

    def closeEvent(self, event):

        self._closing = True

        self.history_page.request_shutdown()
        self.alerts_page.request_shutdown()
        self.report_dialog.request_shutdown()
        if self.analytics_dialog is not None:
            self.analytics_dialog.request_shutdown()
        if self.remote_dialog is not None:
            self.remote_dialog.request_shutdown()

        if self.monitoring_controller.isRunning():

            self.monitoring_controller.requestInterruption()

        monitoring_running = (
            self.monitoring_controller.isRunning()
        )

        history_running = (
            self.history_page.is_busy() or self.alerts_page.is_busy() or self.report_dialog.is_busy()
            or (self.analytics_dialog is not None and self.analytics_dialog.is_busy())
            or (self.remote_dialog is not None and self.remote_dialog.is_busy())
        )

        if monitoring_running or history_running:

            event.ignore()

            self.overview_page.set_monitoring_status(
                "Stopping", "warning"
            )

            self.statusBar().showMessage(
                "Stopping services and flushing database queue..."
            )

            return

        event.accept()
