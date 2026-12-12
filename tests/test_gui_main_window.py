"""Main window integration tests with no live monitoring or MySQL writes."""
from unittest.mock import MagicMock
import pytest
from PySide6.QtGui import QCloseEvent
import ui.main_window as main_module
from ui.main_window import MainWindow
from ui.widgets.sidebar import Sidebar

pytestmark = pytest.mark.gui

@pytest.fixture
def snapshot():
    g=1024**3; m=1024**2
    p=dict(pid=10,name='python.exe',cpu_percent=20,memory_percent=1,memory_rss=m,threads=2,create_time=1)
    p2=dict(p,pid=20,name='Code.exe',cpu_percent=5,memory_rss=2*m)
    return dict(system=dict(hostname='test-host',os='Windows',os_release='11',processor='Test CPU',architecture='AMD64',uptime_seconds=3600),cpu=dict(usage_percent=25,physical_cores=2,logical_cores=4,per_core_usage=[10,20,30,40],frequency=dict(current=2500,min=1000,max=3000)),memory=dict(ram=dict(total=16*g,used=8*g,available=8*g,free=8*g,usage_percent=50),swap=dict(total=2*g,used=g,free=g,usage_percent=50)),disk=dict(partitions=[dict(device='C:',mountpoint='C:',filesystem='NTFS',total=100*g,used=40*g,free=60*g,usage_percent=40)],io=dict(read_speed=m,write_speed=2*m)),network=dict(interfaces=[],io=dict(download_speed=2*m,upload_speed=m,total_received=g,total_sent=g)),process=dict(total_processes=2,collected_processes=2,processes=[p,p2],top_cpu=[p],top_memory=[p2]),process_metadata=dict(is_ready=True,updated_at='2026-12-11T12:00:00+00:00',error=None,collection_time_ms=15))


@pytest.fixture
def window(qtbot, monkeypatch):
    worker = MagicMock()
    worker.isRunning.return_value = False
    def setup_monitoring(self):
        self.monitoring_controller = worker
    monkeypatch.setattr(MainWindow, "setup_monitoring", setup_monitoring)
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w.history_page, "ensure_systems_loaded", MagicMock())
    yield w
    worker.isRunning.return_value = False
    w.history_page.request_shutdown()
    assert w.history_page.controller.wait(3000)
    w.close()


def test_initial_page(window):
    assert window.stacked_widget.count() == len(Sidebar.PAGES)
    assert window.stacked_widget.currentIndex() == 0
    assert window.page_title.text() == "Overview"


def test_navigation(window):
    for i, name in enumerate(Sidebar.PAGES):
        window.change_page(i)
        assert window.stacked_widget.currentIndex() == i
        assert window.page_title.text() == name
        assert window.sidebar.buttons[i].isChecked()
    window.history_page.ensure_systems_loaded.assert_called_once()


def test_invalid_navigation(window):
    window.change_page(-1)
    window.change_page(window.stacked_widget.count())
    assert window.stacked_widget.currentIndex() == 0


def test_overview_snapshot(window, snapshot):
    window.on_snapshot_ready(snapshot)
    assert not window._display_error
    assert window.overview_page.cpu_card.value_label.text() == "25.0%"
    assert list(window.overview_page.chart.series["CPU"]) == [25]


def test_active_page_only(window, snapshot, monkeypatch):
    mocks = []
    for _, page in window.realtime_pages:
        mock = MagicMock()
        monkeypatch.setattr(page, "update_snapshot", mock)
        mocks.append(mock)
    window.on_snapshot_ready(snapshot)
    mocks[0].assert_called_once_with(snapshot)
    for mock in mocks[1:]:
        mock.assert_not_called()
    assert not window._display_error


def test_history_page_no_realtime_update(window, snapshot, monkeypatch):
    window.change_page(6)
    mocks = []
    for _, page in window.realtime_pages:
        mock = MagicMock()
        monkeypatch.setattr(page, "update_snapshot", mock)
        mocks.append(mock)
    window.on_snapshot_ready(snapshot)
    assert len(window.chart_history.samples) == 1
    for mock in mocks:
        mock.assert_not_called()


def test_restore_on_navigation(window, snapshot):
    for value in (10, 20, 30):
        snapshot["cpu"]["usage_percent"] = value
        window.on_snapshot_ready(snapshot)
    window.change_page(1)
    assert not window._display_error
    assert list(window.cpu_page.total_chart.series["CPU"]) == [10, 20, 30]
    window.change_page(0)
    assert list(window.overview_page.chart.series["CPU"]) == [10, 20, 30]
    window.change_page(0)
    assert list(window.overview_page.chart.series["CPU"]) == [10, 20, 30]


def test_database_statistics(window):
    stats = dict(successful_writes=3, failed_writes=0, pending_snapshots=2,
                 dropped_snapshots=0, retry_attempts=4, in_flight_snapshots=1)
    window.on_database_statistics(stats)
    window.on_database_status("Retrying connection", "warning")
    card = window.overview_page.database_card
    assert card.success_card.value_label.text() == "3"
    assert card.info_labels["retry_attempts"].text() == "4"
    assert card.status.text_label.text() == "Retrying connection"
    assert "DB Saved: 3" in window.statusBar().currentMessage()


def test_display_error(window, snapshot, monkeypatch):
    monkeypatch.setattr(window.overview_page, "update_snapshot", MagicMock(side_effect=ValueError("test error")))
    window.on_snapshot_ready(snapshot)
    assert window._display_error
    assert "test error" in window.statusBar().currentMessage()


def test_close_idle(window):
    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted()
    assert window._closing
    window.monitoring_controller.requestInterruption.assert_not_called()


def test_close_monitoring_busy(window):
    window.monitoring_controller.isRunning.return_value = True
    event = QCloseEvent()
    window.closeEvent(event)
    assert not event.isAccepted()
    window.monitoring_controller.requestInterruption.assert_called_once()
    assert "flushing database queue" in window.statusBar().currentMessage()


def test_close_history_busy(window, monkeypatch):
    monkeypatch.setattr(window.history_page, "is_busy", lambda: True)
    event = QCloseEvent()
    window.closeEvent(event)
    assert not event.isAccepted()
    assert window.history_page._closing


def test_shutdown_waits_for_workers(window, monkeypatch):
    timer = MagicMock()
    monkeypatch.setattr(main_module, "QTimer", timer)
    window.monitoring_controller.isRunning.return_value = True
    window.check_shutdown()
    timer.singleShot.assert_not_called()
    window.monitoring_controller.isRunning.return_value = False
    window.check_shutdown()
    timer.singleShot.assert_called_once_with(0, window.close)


def test_ignore_snapshots_while_closing(window, snapshot):
    window._closing = True
    window.on_snapshot_ready(snapshot)
    assert window.latest_snapshot is None
    assert len(window.chart_history.samples) == 0
