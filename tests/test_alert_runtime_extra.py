"""Focused runtime failure-path tests with no database access."""
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

from services.alert_runtime import AlertRuntime

BASE = datetime(2026, 12, 12, tzinfo=timezone.utc)


def frame(t, cpu=0, ram=0):
    stamp = ((BASE + timedelta(seconds=t)).isoformat(), t)
    return {'cpu': {'usage_percent': cpu},
            'memory': {'ram': {'usage_percent': ram},
                       'swap': {'total': 1, 'usage_percent': 0}},
            'disk': {'partitions': []},
            'alert_source': {'cpu': stamp, 'memory': stamp, 'disk': stamp}}


def runtime():
    writer = Mock(system_id=1)
    writer.get_statistics.return_value = {}
    writer.submit.return_value = True
    return AlertRuntime({}, writer=writer), writer


def test_unavailable_source_is_not_counted():
    r, writer = runtime()
    data = frame(0, cpu=100)
    data['alert_source']['cpu'] = (None, None)
    assert r.observe(data) == ()
    assert r.get_statistics()['evaluation']['accepted_frames'] == 3
    assert r.get_statistics()['evaluation_errors'] == 0
    writer.submit.assert_not_called()


def test_bad_cpu_timestamp_does_not_prevent_ram_alert():
    r, writer = runtime()
    for t in range(3):
        data = frame(t, cpu=100, ram=90)
        data['alert_source']['cpu'] = ('invalid timestamp', t)
        events = r.observe(data)
    assert len(events) == 1 and events[0].metric == 'ram'
    writer.submit.assert_called_once_with(events[0])
    stats = r.get_statistics()
    assert stats['evaluation_errors'] == 3
    assert 'ValueError' in stats['last_evaluation_error']
    assert stats['active_alerts'] == 1


def test_writer_rejection_does_not_hide_generated_event():
    r, writer = runtime()
    writer.submit.return_value = False
    for t in range(3):
        events = r.observe(frame(t, cpu=100))
    assert len(events) == 1
    writer.submit.assert_called_once_with(events[0])
    assert len(r.active_alerts()) == 1
    # Generation is not a database receipt; the writer owns rejection counters.
    assert r.get_statistics()['evaluation']['emitted_events'] == 1


def test_runtime_lifecycle_delegates_to_writer(monkeypatch):
    from services import alert_runtime
    writer = Mock()
    writer.system_id = None
    writer.stop.return_value = True
    factory = Mock(return_value=writer)
    monkeypatch.setattr(alert_runtime, 'AlertWriter', factory)
    system = {'hostname': 'test-only'}
    r = AlertRuntime(system)
    factory.assert_called_once_with(system)
    r.start()
    r.request_stop()
    assert r.stop(2) is True
    writer.start.assert_called_once_with()
    writer.request_stop.assert_called_once_with()
    writer.stop.assert_called_once_with(2)
