"""Qt integration tests: no MySQL writes or live monitoring."""
from datetime import datetime, timedelta, timezone
from threading import Event
import warnings
from unittest.mock import Mock, MagicMock

import pytest
from PySide6.QtCore import QDateTime
from PySide6.QtGui import QCloseEvent
from services.academic_analytics import AcademicAnalyticsService
from ui.pages.academic_analytics_dialog import AcademicAnalyticsDialog

pytestmark = pytest.mark.gui
START = datetime(2026, 12, 11)
END = START + timedelta(minutes=15)


def make_analysis(empty=False, bucket_seconds=300):
    cpu = [] if empty else [dict(snapshot_id=1, collected_at=START, usage_percent=20),
                            dict(snapshot_id=2, collected_at=START+timedelta(minutes=10), usage_percent=80)]
    return AcademicAnalyticsService.analyze_records(1, START, END, bucket_seconds=bucket_seconds,
                                                       cpu=cpu, memory=[], disk=[], network=[])


@pytest.fixture
def dashboard(qtbot):
    generator = Mock(return_value=make_analysis())
    dialog = AcademicAnalyticsDialog(generator=generator)
    qtbot.addWidget(dialog)
    yield dialog, generator
    assert dialog.worker.wait(5000)
    dialog.request_shutdown()


def open_and_wait(dialog, qtbot):
    assert dialog.open_analysis(1, START, END)
    qtbot.waitUntil(lambda: not dialog.is_busy(), timeout=10000)


def test_initial_controls(dashboard):
    dialog, generator = dashboard
    assert not dialog.analyze_button.isEnabled()
    assert not dialog.export_button.isEnabled()
    assert not dialog.chart_selector.isEnabled()
    assert not generator.called


def test_analysis_result(dashboard, qtbot):
    dialog, generator = dashboard
    open_and_wait(dialog, qtbot)
    generator.assert_called_once_with(1, START, END, bucket_seconds=300)
    assert dialog.table.rowCount() == 6
    assert dialog.table.item(0, 5).text() == '50.0000'
    assert 'Snapshots: 2' in dialog.summary_label.text()
    assert '2/3' in dialog.summary_label.text()
    assert dialog.export_button.isEnabled()
    assert dialog._canvas.figure is dialog._figure


def test_switch_charts_no_query(dashboard, qtbot):
    from PySide6.QtWidgets import QApplication
    dialog, generator = dashboard
    open_and_wait(dialog, qtbot)
    # Capture rather than raise inside Qt callbacks: Matplotlib can catch
    # exceptions raised by its idle-draw handler.
    with warnings.catch_warnings(record=True) as observed:
        warnings.simplefilter('always')
        for index in range(dialog.chart_selector.count()):
            dialog.chart_selector.setCurrentIndex(index)
            assert dialog._figure is not None
            assert dialog._figure.axes[0].get_title()
        dialog.chart_selector.setCurrentIndex(dialog.chart_selector.findData('histogram'))
        assert dialog.metric_selector.isEnabled()
        dialog.metric_selector.setCurrentIndex(dialog.metric_selector.findData('ram'))
        assert 'RAM' in dialog._figure.axes[0].get_title()
        QApplication.processEvents()
        dialog._canvas.draw()
    assert not any('constrained_layout not applied' in str(w.message) for w in observed)
    assert generator.call_count == 1


def test_export_no_overwrite(dashboard, qtbot, tmp_path):
    dialog, generator = dashboard
    open_and_wait(dialog, qtbot)
    path = tmp_path / 'chart.png'
    assert dialog.export_to(path)
    original = path.read_bytes()
    assert original.startswith(b'\x89PNG\r\n\x1a\n')
    assert not dialog.export_to(path)
    assert path.read_bytes() == original
    assert dialog._figure.canvas is dialog._canvas
    assert generator.call_count == 1


def test_empty_data(dashboard, qtbot):
    dialog, generator = dashboard
    generator.return_value = make_analysis(empty=True)
    open_and_wait(dialog, qtbot)
    assert 'No data' in dialog.status_label.text()
    assert dialog.table.item(0, 5).text() == 'N/A'
    assert dialog._figure is not None


def test_failure_clears_previous_result(dashboard, qtbot):
    dialog, generator = dashboard
    open_and_wait(dialog, qtbot)
    generator.side_effect = RuntimeError('test failure')
    assert dialog.run_analysis()
    qtbot.waitUntil(lambda: not dialog.is_busy(), timeout=10000)
    assert 'failed' in dialog.status_label.text()
    assert dialog.table.rowCount() == 0
    assert dialog._figure is None
    assert not dialog.export_button.isEnabled()


def test_rerun_bucket_selection(dashboard, qtbot):
    dialog, generator = dashboard
    open_and_wait(dialog, qtbot)
    dialog.bucket_selector.setCurrentIndex(dialog.bucket_selector.findData(60))
    generator.return_value = make_analysis(bucket_seconds=60)
    assert dialog.run_analysis()
    qtbot.waitUntil(lambda: not dialog.is_busy(), timeout=10000)
    generator.assert_called_with(1, START, END, bucket_seconds=60)
    assert 'Bucket: 60s' in dialog.summary_label.text()


def test_busy_shutdown_waits(qtbot):
    entered, release = Event(), Event()
    def generate(*args, **kwargs):
        entered.set()
        if not release.wait(5):
            raise RuntimeError('test wait expired')
        return make_analysis()
    dialog = AcademicAnalyticsDialog(generator=generate)
    qtbot.addWidget(dialog)
    try:
        assert dialog.open_analysis(1, START, END)
        qtbot.waitUntil(entered.is_set, timeout=3000)
        assert dialog.is_busy()
        assert not dialog.run_analysis()
        event = QCloseEvent()
        dialog.closeEvent(event)
        assert not event.isAccepted()
        dialog.request_shutdown()
        assert dialog.is_busy()
    finally:
        release.set()
        assert dialog.worker.wait(5000)
    qtbot.waitUntil(lambda: not dialog.is_busy(), timeout=5000)
    assert dialog._analysis is None
    assert not dialog.isVisible()


def test_main_window_history_entry(qtbot, monkeypatch):
    from ui.main_window import MainWindow
    from ui.pages import academic_analytics_dialog as module
    worker = MagicMock()
    worker.isRunning.return_value = False
    monkeypatch.setattr(MainWindow, 'setup_monitoring', lambda self: setattr(self, 'monitoring_controller', worker))
    generator = Mock(return_value=make_analysis())
    monkeypatch.setattr(module, 'AcademicAnalyticsDialog', lambda parent: AcademicAnalyticsDialog(parent, generator=generator))
    window = MainWindow()
    qtbot.addWidget(window)
    try:
        page = window.history_page
        monkeypatch.setattr(page, 'ensure_systems_loaded', lambda: None)
        assert window.analytics_dialog is None
        assert window.analytics_button.isHidden()
        window.change_page(6)
        assert not window.analytics_button.isHidden()
        page.system_selector.addItem('test system', 1)
        page.range_selector.setCurrentIndex(page.range_selector.findText('Custom'))
        for widget, dt in [(page.start_input, START), (page.end_input, END)]:
            widget.setDateTime(QDateTime.fromMSecsSinceEpoch(int(dt.replace(tzinfo=timezone.utc).timestamp()*1000)))
        window.open_academic_analytics()
        dialog = window.analytics_dialog
        assert dialog is not None
        qtbot.waitUntil(lambda: not dialog.is_busy(), timeout=10000)
        generator.assert_called_once_with(1, START, END, bucket_seconds=300)
        window.change_page(0)
        assert window.analytics_button.isHidden()
        assert window.stacked_widget.count() == 9
    finally:
        if window.analytics_dialog is not None:
            assert window.analytics_dialog.worker.wait(5000)
        window.close()


def test_retired_canvas_ignores_deferred_draw(dashboard, qtbot, monkeypatch):
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    dialog, generator = dashboard
    open_and_wait(dialog, qtbot)
    old = dialog._canvas
    dialog.chart_selector.setCurrentIndex(dialog.chart_selector.findData('correlation'))
    assert old.retired
    assert not dialog._canvas.retired
    draw = Mock()
    monkeypatch.setattr(FigureCanvasQTAgg, 'draw', draw)
    old.draw()
    draw.assert_not_called()
    dialog._canvas.draw()
    draw.assert_called_once()
    assert generator.call_count == 1
