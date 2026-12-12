"""Deterministic controller integration tests; fake clock and I/O, real Qt signals.

run() is called synchronously in these tests, not as a started QThread.
This exercises the orchestration and cleanup paths without sleeping or MySQL.
"""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from ui.controllers import monitoring_controller as module

pytestmark = pytest.mark.gui


def stats(**updates):
    result = dict(submitted_snapshots=1, successful_writes=1,
                  failed_writes=0, dropped_snapshots=0, pending_snapshots=0,
                  in_flight_snapshots=0, retry_attempts=0, recovered_snapshots=0,
                  last_snapshot_id=10, last_write_time_ms=1.,
                  average_write_time_ms=1., last_error=None,
                  is_running=True, is_retrying=False)
    result.update(updates)
    return result


@pytest.mark.parametrize('updates,expected', [
    ({'is_retrying': True}, ('Retrying connection', 'warning')),
    ({'last_error': 'offline'}, ('Write error', 'error')),
    ({'is_running': False}, ('Stopped', 'idle')),
    ({'pending_snapshots': 20}, ('Queue full', 'warning')),
    ({}, ('Saving data', 'success')),
    ({'successful_writes': 0}, ('Waiting for first write', 'info')),
])
def test_database_status_mapping(qapp, updates, expected):
    controller = module.MonitoringController()
    writer = Mock()
    writer.get_statistics.return_value = stats(**updates)
    received, summaries = [], []
    controller.database_status_changed.connect(lambda text, level: received.append((text, level)))
    controller.database_statistics.connect(summaries.append)
    result = controller.publish_database_statistics(writer)
    assert received == [expected]
    assert summaries[0]['queue_capacity'] == controller.queue_capacity
    assert summaries[0]['interval'] == controller.database_interval
    assert result['successful_writes'] == stats(**updates)['successful_writes']


class ControlledController(module.MonitoringController):
    def __init__(self, clock, rules=None):
        super().__init__(alert_rules=rules)
        self.clock = clock
        self.interval = 1.
        self.database_interval = 5.

    def isInterruptionRequested(self):
        return self.clock.now >= 3

    def msleep(self, milliseconds):
        # One virtual second per iteration; never sleep in the test.
        self.clock.now += 1


@pytest.fixture
def setup(qapp, monkeypatch):
    clock = SimpleNamespace(now=0.)
    monkeypatch.setattr(module, 'time', SimpleNamespace(monotonic=lambda: clock.now))
    monitor, writer, alerts = Mock(), Mock(), Mock()
    system = {'hostname': 'test-only'}
    snapshot = {'system': system, 'cpu': {'usage_percent': 10}}
    monitor.get_system_info.return_value = system
    monitor.get_snapshot.return_value = snapshot
    writer.is_running.return_value = True
    writer.submit.return_value = True
    writer.get_statistics.side_effect = lambda: stats(is_running=writer.is_running.return_value)
    def stop(**kwargs):
        writer.is_running.return_value = False
        return True
    writer.stop.side_effect = stop
    alerts.observe.return_value = ()
    alerts.active_alerts.return_value = ()
    alerts.get_statistics.return_value = {'system_id': 1, 'status': 'ready'}
    alerts.stop.return_value = True
    monitor_factory = Mock(return_value=monitor)
    writer_factory = Mock(return_value=writer)
    alert_factory = Mock(return_value=alerts)
    monkeypatch.setattr(module, 'MonitorService', monitor_factory)
    monkeypatch.setattr(module, 'DatabaseWriter', writer_factory)
    monkeypatch.setattr(module, 'AlertRuntime', alert_factory)
    c = ControlledController(clock, rules={})
    signals = SimpleNamespace(snapshots=[], events=[], active=[], alert_stats=[],
                              status=[], db_status=[], errors=[], alert_errors=[])
    c.snapshot_ready.connect(signals.snapshots.append)
    c.alert_events_ready.connect(signals.events.append)
    c.active_alerts_ready.connect(signals.active.append)
    c.alert_statistics.connect(signals.alert_stats.append)
    c.status_changed.connect(lambda a,b: signals.status.append((a,b)))
    c.database_status_changed.connect(lambda a,b: signals.db_status.append((a,b)))
    c.error_occurred.connect(signals.errors.append)
    c.alert_error.connect(signals.alert_errors.append)
    return SimpleNamespace(c=c, monitor=monitor, writer=writer, alerts=alerts,
                           signals=signals, alert_factory=alert_factory,
                           snapshot=snapshot, system=system, monitor_factory=monitor_factory)


def test_monitoring_and_alerts_use_independent_cadence(setup):
    s = setup
    event = ('generated-event',)
    s.alerts.observe.side_effect = [(), event, ()]
    s.c.run()
    assert s.monitor.get_snapshot.call_count == 3
    assert s.alerts.observe.call_count == 3
    s.writer.submit.assert_called_once_with(s.snapshot)
    assert s.signals.events == [event]
    assert len(s.signals.snapshots) == len(s.signals.active) == 3
    s.alert_factory.assert_called_once_with(s.system, rules={})
    s.monitor.stop.assert_called_once_with()
    s.alerts.request_stop.assert_called_once_with()
    s.writer.stop.assert_called_once()
    s.alerts.stop.assert_called_once()
    assert s.signals.status[-1] == ('Stopped', 'idle')
    assert not s.signals.errors and not s.signals.alert_errors


def test_alert_failure_does_not_stop_snapshot_monitoring(setup):
    s = setup
    s.alerts.observe.side_effect = [RuntimeError('evaluation'), (), ()]
    s.c.run()
    assert len(s.signals.snapshots) == 3
    assert s.alerts.observe.call_count == 3
    s.writer.submit.assert_called_once()
    assert s.signals.alert_errors == ['Alert evaluation error: evaluation']
    assert s.signals.status[-1] == ('Stopped', 'idle')


def test_collection_failure_skips_alert_evaluation(setup):
    s = setup
    s.monitor.get_snapshot.side_effect = [RuntimeError('collection'), s.snapshot, s.snapshot]
    s.c.run()
    assert len(s.signals.snapshots) == s.alerts.observe.call_count == 2
    assert s.signals.errors == ['RuntimeError: collection']
    assert ('Collection error', 'error') in s.signals.status
    s.writer.submit.assert_called_once_with(s.snapshot)


@pytest.mark.parametrize('failure,expected', [
    (False, ('Snapshot rejected', 'warning')),
    (RuntimeError('submit'), ('Submission error', 'error')),
])
def test_snapshot_submission_failure_does_not_stop_alerts(setup, failure, expected):
    s = setup
    if isinstance(failure, Exception):
        s.writer.submit.side_effect = failure
    else:
        s.writer.submit.return_value = failure
    s.c.run()
    assert expected in s.signals.db_status
    assert s.alerts.observe.call_count == 3
    assert s.signals.status[-1] == ('Stopped', 'idle')


def test_shutdown_timeout_reports_unresolved_alerts(setup):
    s = setup
    s.alerts.stop.return_value = False
    s.c.run()
    assert 'Alert shutdown timeout; pending outcomes unresolved' in s.signals.alert_errors
    assert s.signals.status[-1] == ('Stopped', 'idle')


def test_monitor_initialization_failure_is_reported(setup):
    s = setup
    s.monitor_factory.side_effect = RuntimeError('initialization')
    s.c.run()
    assert s.signals.errors == ['RuntimeError: initialization']
    assert ('Initialization failed', 'error') in s.signals.status
    assert s.signals.status[-1] == ('Stopped', 'idle')
    s.writer.start.assert_not_called()
    s.alerts.start.assert_not_called()
