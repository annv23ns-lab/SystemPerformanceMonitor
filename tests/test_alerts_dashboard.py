"""Qt dashboard tests, no real database or physical load."""
from datetime import datetime, timezone
from threading import Event
from unittest.mock import MagicMock
import pytest
from services.alert_service import AlertEvent, ActiveAlert, Severity, EventType
from ui.pages.alerts_page import AlertsPage, local_time

pytestmark = pytest.mark.gui
NOW = datetime(2026, 12, 12, tzinfo=timezone.utc)
KEY = 'a' * 32
EPISODE = 'b' * 32


def row(**changes):
    return dict(event_id=1, event_key=KEY, system_id=1, episode_id=EPISODE, metric='cpu',
                resource_key='cpu', event_type='activation', severity='warning',
                previous_severity='normal', metric_value=90.0, threshold=85.0,
                created_at=NOW.replace(tzinfo=None), observed_span_seconds=2.0,
                acknowledged_at=None) | changes


@pytest.fixture
def page(qtbot):
    repo = MagicMock()
    repo.get_events.return_value = [row()]
    repo.acknowledge.return_value = row(acknowledged_at=NOW.replace(tzinfo=None))
    widget = AlertsPage(repository=repo)
    qtbot.addWidget(widget)
    widget.show()
    yield widget, repo
    widget.request_shutdown()
    assert widget.controller.wait(3000)
    widget.close()


def ready(widget):
    widget.set_statistics(dict(system_id=1, status='ready', active_alerts=1,
                               successful_writes=2, pending_events=1))


def load(qtbot, widget):
    with qtbot.waitSignal(widget.controller.finished, timeout=3000):
        widget.load_history()
    qtbot.waitUntil(lambda: not widget._busy)


def test_registration_gate(page):
    w, repo = page
    assert not w.refresh_button.isEnabled()
    w.load_history()
    repo.get_events.assert_not_called()
    ready(w)
    assert w.refresh_button.isEnabled()
    assert 'Saved: 2' in w.summary.text()


def test_active_missing_is_not_recovery(page):
    w, _ = page
    active = ActiveAlert(EPISODE, 1, 'cpu', 'cpu', Severity.WARNING, NOW, NOW, 90., False)
    w.set_active_alerts((active,))
    assert w.active_table.rowCount() == 1
    assert 'Missing' in w.active_table.item(0, 4).text()
    w.set_active_alerts(())
    assert w.active_table.rowCount() == 0


def test_session_bound_and_separation(page):
    w, repo = page
    event = AlertEvent(KEY, EPISODE, 1, 'cpu', 'cpu', EventType.ACTIVATION,
                       Severity.WARNING, Severity.NORMAL, 90., 85., NOW, 2.)
    w.add_events((event,) * 205)
    assert w.session_table.rowCount() == 200
    assert w.history_table.rowCount() == 0
    repo.get_events.assert_not_called()


def test_history_filters(qtbot, page):
    w, repo = page
    ready(w)
    w.metric_combo.setCurrentIndex(w.metric_combo.findData('cpu'))
    w.severity.setCurrentIndex(w.severity.findData('warning'))
    load(qtbot, w)
    assert w.history_table.rowCount() == 1
    args, kwargs = repo.get_events.call_args
    assert args[0] == 1 and args[2] > args[1]
    assert kwargs == dict(metric='cpu', severity='warning', limit=200)
    assert args[1].utcoffset().total_seconds() == 0


def test_acknowledgement(qtbot, page):
    w, repo = page
    ready(w)
    load(qtbot, w)
    w.history_table.selectRow(0)
    assert w.ack_button.isEnabled()
    with qtbot.waitSignal(w.controller.finished, timeout=3000):
        w.acknowledge_selected()
    qtbot.waitUntil(lambda: not w._busy)
    repo.acknowledge.assert_called_once_with(1, KEY)
    assert not w.ack_button.isEnabled()
    assert w.history_table.item(0, 6).text() != '—'


def test_recovery_cannot_acknowledge(qtbot, page):
    w, repo = page
    ready(w)
    repo.get_events.return_value = [row(severity='normal', event_type='recovery')]
    load(qtbot, w)
    w.history_table.selectRow(0)
    assert not w.ack_button.isEnabled()
    w.acknowledge_selected()
    repo.acknowledge.assert_not_called()


def test_query_failure(qtbot, page):
    w, repo = page
    ready(w)
    repo.get_events.side_effect = RuntimeError('offline')
    load(qtbot, w)
    assert 'offline' in w.history_status.text()
    assert w.refresh_button.isEnabled()


def test_filter_change_clears_stale_rows(qtbot, page):
    w, _ = page
    ready(w)
    load(qtbot, w)
    w.metric_combo.setCurrentIndex(1)
    assert w.history_table.rowCount() == 0
    assert not w.ack_button.isEnabled()


def test_shutdown_while_query_running(qtbot, page):
    w, repo = page
    ready(w)
    entered, release = Event(), Event()
    def blocked(*args, **kwargs):
        entered.set()
        if not release.wait(2):
            raise RuntimeError('test timed out')
        return [row()]
    repo.get_events.side_effect = blocked
    w.load_history()
    try:
        qtbot.waitUntil(entered.is_set)
        assert w.is_busy()
        w.request_shutdown()
        assert not w.refresh_button.isEnabled()
    finally:
        release.set()
    qtbot.waitUntil(lambda: not w.is_busy())
    assert w.history_table.rowCount() == 0


def test_local_time_utc_contract():
    assert local_time(None) == '—'
    assert local_time(NOW) == local_time(NOW.replace(tzinfo=None))
