from datetime import datetime, timezone, timedelta
from dataclasses import replace
from threading import Event
from time import monotonic, sleep
from unittest.mock import Mock

import pytest
from services.alert_service import AlertService
from services.alert_runtime import AlertRuntime
from services.alert_writer import AlertWriter

BASE = datetime(2026, 12, 12, tzinfo=timezone.utc)

class Transient(Exception):
    pass


def until(predicate, timeout=3):
    end = monotonic() + timeout
    while monotonic() < end:
        if predicate():
            return
        sleep(.005)
    assert predicate(), 'Timed out waiting for background worker'


def frame(t, cpu=0, ram=0, swap=0, swap_total=1, disk=0, disk_t=None, parts=None):
    def stamp(n):
        return ((BASE + timedelta(seconds=n)).isoformat(), n)
    return {'cpu': {'usage_percent': cpu}, 'memory': {'ram': {'usage_percent': ram},
             'swap': {'total': swap_total, 'usage_percent': swap}},
            'disk': {'partitions': [{'mountpoint': 'C:', 'usage_percent': disk}] if parts is None else parts},
            'alert_source': {'cpu': stamp(t), 'memory': stamp(t), 'disk': stamp(t if disk_t is None else disk_t)}}


def setup_writer(repo=None, **kwargs):
    if repo is None:
        repo = Mock()
        repo.register_system.return_value = 17
        repo.save_event.return_value = 1
    opts = dict(retryable_errors=(Transient,), retry_window=.2, initial_retry_delay=.01, max_retry_delay=.02, shutdown_grace=.5)
    opts.update(kwargs)
    writer = AlertWriter({'hostname':'test'}, repository=repo, **opts)
    writer.start()
    return writer, repo


def sample_event():
    engine = AlertService(17)
    for t in range(3):
        output = engine.evaluate('cpu', {'cpu': 99}, observed_at=BASE+timedelta(seconds=t), monotonic_time=t)
    return output[0]


@pytest.fixture
def runtime():
    w, repo = setup_writer()
    r = AlertRuntime({}, writer=w)
    until(lambda: w.system_id == 17)
    yield r, repo
    assert r.stop(2)


def test_live_cpu_and_recovery(runtime):
    r, repo = runtime
    events = [e for i,v in enumerate([100,100,100,70,70,70]) for e in r.observe(frame(i, cpu=v))]
    assert [e.event_type.value for e in events] == ['activation','recovery']
    assert [e.severity.value for e in events] == ['critical','normal']
    assert events[0].episode_id == events[1].episode_id
    assert r.active_alerts() == ()
    until(lambda:r.get_statistics()['successful_writes']==2)
    assert [c.args[0] for c in repo.save_event.call_args_list] == events


def test_disk_cache(runtime):
    r, _ = runtime
    events = [e for i in range(21) for e in r.observe(frame(i, disk=99, disk_t=(i//10)*10))]
    assert len(events)==1 and events[0].metric=='disk'
    assert events[0].created_at==BASE+timedelta(seconds=20)
    assert r.get_statistics()['evaluation']['ignored_frames']==18


def test_swap_absent(runtime):
    r,_=runtime
    assert not any(e for i in range(3) for e in r.observe(frame(i,swap=100,swap_total=0)))
    assert r.get_statistics()['evaluation']['missing_observations']==3


def test_disk_duplicate_identity(runtime):
    r,_=runtime
    parts=[{'mountpoint':'C:', 'usage_percent':99}]*2
    for i in range(3):
        assert r.observe(frame(i*10,parts=parts))==()
    assert r.get_statistics()['evaluation']['invalid_observations']==3


def test_registration_pending():
    repo=Mock(); gate=Event()
    def register(_):
        assert gate.wait(2)
        return 17
    repo.register_system.side_effect=register
    w,_=setup_writer(repo)
    r=AlertRuntime({},writer=w)
    try:
        assert r.observe(frame(0,cpu=100))==()
        assert r.get_statistics()['skipped_snapshots']==1
    finally:
        gate.set(); assert r.stop(2)


def test_registration_retry():
    repo=Mock(); repo.register_system.side_effect=[Transient('offline'),17]
    w,_=setup_writer(repo)
    try:
        until(lambda:w.system_id==17)
        assert w.get_statistics()['registration_retries']==1
    finally:
        assert w.stop(2)


def test_registration_fatal():
    repo=Mock(); repo.register_system.side_effect=ValueError('bad schema')
    w,_=setup_writer(repo)
    try:
        until(lambda:not w.get_statistics()['is_running'])
        assert w.system_id is None and w.get_statistics()['status']=='registration_failed'
        assert repo.register_system.call_count==1
    finally:
        assert w.stop(2)


def test_retry_preserves_key():
    repo=Mock(); repo.register_system.return_value=17
    repo.save_event.side_effect=[Transient('offline'),1]
    w,_=setup_writer(repo)
    try:
        until(lambda:w.system_id==17)
        event=sample_event(); assert w.submit(event)
        until(lambda:w.get_statistics()['successful_writes']==1)
        assert w.get_statistics()['recovered_events']==1
        assert [c.args[0] for c in repo.save_event.call_args_list]==[event,event]
    finally:
        assert w.stop(2)


def test_no_retry_ambiguous_commit():
    repo=Mock(); repo.register_system.return_value=17
    repo.save_event.side_effect=RuntimeError('commit uncertain')
    w,_=setup_writer(repo)
    try:
        until(lambda:w.system_id==17); assert w.submit(sample_event())
        until(lambda:w.get_statistics()['failed_writes']==1)
        assert repo.save_event.call_count==1
    finally:
        assert w.stop(2)


def test_retry_expired(monkeypatch):
    # Simulate retry time, not OS scheduling: the first 10 ms wait fits
    # within the 25 ms window, while the second wait reaches the deadline.
    from services import alert_writer as writer_module

    repo = Mock()
    repo.register_system.return_value = 17
    repo.save_event.side_effect = Transient('offline')
    w = AlertWriter({'hostname': 'test'}, repository=repo,
                    retryable_errors=(Transient,), retry_window=.025,
                    initial_retry_delay=.01, max_retry_delay=.02,
                    shutdown_grace=.5)
    now = [0.0]
    waits = []
    real_wait = w._cv.wait

    def simulated_wait(timeout=None):
        if timeout is None:
            # Preserve the real condition wait used by the idle worker.
            return real_wait()
        assert timeout > 0
        waits.append(timeout)
        now[0] += timeout
        return False

    monkeypatch.setattr(writer_module, 'monotonic', lambda: now[0])
    monkeypatch.setattr(w._cv, 'wait', simulated_wait)
    w.start()
    try:
        until(lambda: w.system_id == 17)
        event = sample_event()
        assert w.submit(event)
        until(lambda: w.get_statistics()['failed_writes'] == 1)
        stats = w.get_statistics()
        assert stats['status'] == 'write_error'
        assert stats['retry_attempts'] == 1
        assert stats['submitted_events'] == 1
        assert stats['successful_writes'] == stats['recovered_events'] == 0
        assert stats['pending_events'] == stats['in_flight_events'] == 0
        assert stats['dropped_events'] == 0
        assert [call.args[0] for call in repo.save_event.call_args_list] == [event, event]
        assert waits == pytest.approx([.01, .015])
        assert now[0] == pytest.approx(.025)
    finally:
        assert w.stop(2)


def test_queue_full_and_accounting():
    repo=Mock(); repo.register_system.return_value=17
    entered,release=Event(),Event()
    def save(_):
        entered.set(); assert release.wait(2); return 1
    repo.save_event.side_effect=save
    w,_=setup_writer(repo,queue_size=1)
    try:
        until(lambda:w.system_id==17); e=sample_event(); assert w.submit(e)
        assert entered.wait(1); assert w.submit(e); assert not w.submit(e)
        s=w.get_statistics(); assert (s['submitted_events'],s['pending_events'],s['in_flight_events'],s['dropped_events'])==(2,1,1,1)
    finally:
        release.set(); assert w.stop(2)
    s=w.get_statistics(); assert s['successful_writes']==2 and s['pending_events']==s['in_flight_events']==0


def test_shutdown_bounds_retry():
    repo=Mock(); repo.register_system.return_value=17; repo.save_event.side_effect=Transient('offline')
    w,_=setup_writer(repo,retry_window=90,initial_retry_delay=1,max_retry_delay=5,shutdown_grace=.03)
    try:
        until(lambda:w.system_id==17); e=sample_event(); assert w.submit(e)
        until(lambda:w.get_statistics()['status']=='retrying'); assert w.submit(e)
    finally:
        assert w.stop(2)
    s=w.get_statistics(); assert s['failed_writes']==2 and s['pending_events']==s['in_flight_events']==0


def test_shutdown_before_registration():
    repo=Mock(); repo.register_system.side_effect=Transient('offline')
    w,_=setup_writer(repo,initial_retry_delay=1,max_retry_delay=5)
    until(lambda:w.get_statistics()['status']=='registration_retry')
    assert w.stop(2)
    assert w.system_id is None


def test_wrong_system_rejected():
    w,_=setup_writer()
    try:
        until(lambda:w.system_id==17)
        assert not w.submit(replace(sample_event(),system_id=99))
        assert w.get_statistics()['dropped_events']==1
    finally:
        assert w.stop(2)


def test_inflight_uncertain_shutdown():
    repo=Mock(); repo.register_system.return_value=17
    entered,release=Event(),Event()
    def save(_):
        entered.set(); assert release.wait(2); return 1
    repo.save_event.side_effect=save
    w,_=setup_writer(repo,shutdown_grace=0)
    try:
        until(lambda:w.system_id==17); assert w.submit(sample_event()); assert entered.wait(1)
        assert not w.stop(.01)
        assert w.get_statistics()['in_flight_events']==1
    finally:
        release.set(); assert w.stop(2)


def test_monitor_source_metadata():
    from services.monitor_service import MonitorService
    import json
    m=MonitorService()
    m.disk_monitor.get_partitions=Mock(return_value=[])
    try:
        a=m.get_snapshot(); b=m.get_snapshot()
        assert a['alert_source']['disk']==b['alert_source']['disk']
        assert b['alert_source']['cpu'][1]>a['alert_source']['cpu'][1]
        assert m.disk_monitor.get_partitions.call_count==1
        m.partition_cache.clear()
        c=m.get_snapshot()
        assert c['alert_source']['disk'][1]>b['alert_source']['disk'][1]
        assert m.disk_monitor.get_partitions.call_count==2
        json.dumps(c['alert_source'])
    finally:
        m.stop()
