from unittest.mock import MagicMock
import socket

import pytest
from services.telemetry_transport import HOST, submit_sample
from ui.pages.remote_monitoring_dialog import RemoteMonitoringDialog


def sample(key='client-1', cpu=10):
    return dict(version=1, client_id=key, collected_at='2026-12-13T12:00:00+00:00',
                cpu_percent=cpu, ram_percent=50, disk_percent=70)


@pytest.fixture
def dialog(qtbot):
    widget = RemoteMonitoringDialog()
    qtbot.addWidget(widget)
    widget.port_input.setValue(0)
    widget.show()
    yield widget
    widget.request_shutdown()
    qtbot.waitUntil(lambda: not widget.is_busy(), timeout=10000)
    widget.close()


def start(dialog, qtbot):
    dialog.start_server()
    qtbot.waitUntil(lambda: 'Listening on' in dialog.status_label.text(), timeout=5000)
    return dialog.worker.server.port


def test_initial(dialog):
    assert not dialog.is_busy()
    assert dialog.start_button.isEnabled()
    assert not dialog.stop_button.isEnabled()
    assert dialog.table.rowCount() == 0


def test_two_clients_and_chart(dialog, qtbot):
    port = start(dialog, qtbot)
    submit_sample(sample(), port)
    submit_sample(sample(cpu=20), port)
    submit_sample(sample('client-2', 30), port)
    qtbot.waitUntil(lambda: 'Accepted: 3' in dialog.summary_label.text(), timeout=5000)
    assert dialog.table.rowCount() == 2
    assert dialog.table.item(0, 1).text() == '20.00'
    dialog.client_selector.setCurrentText('client-1')
    qtbot.waitUntil(lambda: len(dialog.curves[0].getData()[1]) == 2, timeout=5000)
    assert list(dialog.curves[0].getData()[1]) == [10, 20]
    dialog.client_selector.setCurrentText('client-2')
    assert list(dialog.curves[0].getData()[1]) == [30]


def test_stop_restart_resets_session(dialog, qtbot):
    port = start(dialog, qtbot)
    submit_sample(sample(), port)
    dialog.stop_server()
    qtbot.waitUntil(lambda: not dialog.is_busy(), timeout=5000)
    assert 'Accepted: 1' in dialog.summary_label.text()
    start(dialog, qtbot)
    assert 'Accepted: 0' in dialog.summary_label.text()
    assert dialog.table.rowCount() == 0


def test_port_conflict(dialog, qtbot):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as other:
        other.bind((HOST, 0))
        other.listen(1)
        dialog.port_input.setValue(other.getsockname()[1])
        dialog.start_server()
        qtbot.waitUntil(lambda: not dialog.is_busy(), timeout=5000)
        assert 'Receiver error:' in dialog.status_label.text()
        assert dialog.start_button.isEnabled()


def test_close_while_running(dialog, qtbot):
    start(dialog, qtbot)
    dialog.close()
    qtbot.waitUntil(lambda: not dialog.is_busy(), timeout=5000)
    assert not dialog.isVisible()


def test_stop_during_start(dialog, qtbot):
    dialog.start_server()
    dialog.stop_server()
    qtbot.waitUntil(lambda: not dialog.is_busy(), timeout=5000)
    assert dialog.start_button.isEnabled()


def test_main_window_network_entry(qtbot, monkeypatch):
    from ui.main_window import MainWindow
    monitor = MagicMock()
    monitor.isRunning.return_value = False
    monkeypatch.setattr(MainWindow, 'setup_monitoring', lambda self: setattr(self, 'monitoring_controller', monitor))
    window = MainWindow()
    qtbot.addWidget(window)
    try:
        assert window.remote_dialog is None
        assert window.remote_button.isHidden()
        window.change_page(4)
        assert not window.remote_button.isHidden()
        window.open_remote_monitoring()
        assert window.remote_dialog is not None
        assert window.stacked_widget.count() == 9
        window.change_page(0)
        assert window.remote_button.isHidden()
        window.remote_dialog.port_input.setValue(0)
        start(window.remote_dialog, qtbot)
        window.close()
        qtbot.waitUntil(lambda: not window.remote_dialog.is_busy(), timeout=5000)
    finally:
        if window.remote_dialog is not None:
            window.remote_dialog.request_shutdown()
            qtbot.waitUntil(lambda: not window.remote_dialog.is_busy(), timeout=10000)
        window.close()


def test_close_joins_worker_before_return(dialog, qtbot):
    start(dialog, qtbot)
    worker = dialog.worker
    dialog.close()
    assert not dialog.is_busy()
    assert not worker.isRunning()
    assert worker.isFinished()
    assert not dialog.isVisible()


def test_close_during_start_and_reopen(dialog, qtbot):
    dialog.start_server()
    worker = dialog.worker
    dialog.close()
    assert not worker.isRunning()
    assert not dialog.is_busy()
    dialog.show()
    assert dialog.start_button.isEnabled()
    port = start(dialog, qtbot)
    submit_sample(sample(), port)
    qtbot.waitUntil(lambda: 'Accepted: 1' in dialog.summary_label.text(), timeout=5000)
    assert dialog.is_busy()
    dialog.reject()
    assert not dialog.is_busy()


def test_done_joins_worker_before_return(dialog, qtbot):
    start(dialog, qtbot)
    worker = dialog.worker
    dialog.done(0)
    assert not worker.isRunning()
    assert not dialog.is_busy()
