from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from services.alert_service import AlertService, AlertRule, Severity, EventType, default_rules

BASE = datetime(2026, 12, 12, tzinfo=timezone.utc)


def frame(engine, t, value, metric="cpu", key=None):
    return engine.evaluate(metric, {key or metric: value}, observed_at=BASE + timedelta(seconds=t), monotonic_time=t)


def run(engine, values, start=0, metric="cpu", key=None, step=1):
    return [event for i, value in enumerate(values)
            for event in frame(engine, start+i*step, value, metric, key)]


@pytest.fixture
def engine():
    return AlertService(1)


def test_defaults():
    rules = default_rules()
    assert [(r.warning, r.critical) for r in rules.values()] == [(85,95),(85,95),(80,90),(90,100)]
    assert rules['disk'].max_gap_seconds == 30


@pytest.mark.parametrize('metric,key,value,step', [('cpu','cpu',85,1),('ram','ram',85,1),('swap','swap',80,1),('disk','C:\\',90,10)])
def test_warning_activation(engine, metric, key, value, step):
    assert not run(engine,[value,value],metric=metric,key=key,step=step)
    event, = frame(engine,2*step,value,metric,key)
    assert (event.event_type,event.severity,event.previous_severity) == (EventType.ACTIVATION,Severity.WARNING,Severity.NORMAL)
    assert event.threshold == value and event.system_id == 1
    assert event.created_at == BASE+timedelta(seconds=2*step)
    assert event.observed_span_seconds == 0


def test_direct_critical(engine):
    event, = run(engine,[95,96,100])
    assert event.severity == Severity.CRITICAL
    assert event.threshold == 95


def test_no_duplicate_events(engine):
    assert len(run(engine,[90]*100)) == 1
    assert engine.counters.emitted_events == 1
    assert len(engine.active_alerts()) == 1


def test_transient_spike(engine):
    assert not run(engine,[100,30,95,95,20,85,84.99])
    assert not engine.active_alerts()


def test_escalation_preserves_critical_streak(engine):
    a,b = run(engine,[85,95,95,95])
    assert a.severity == Severity.WARNING and b.severity == Severity.CRITICAL
    assert b.event_type == EventType.SEVERITY_CHANGE
    assert a.episode_id == b.episode_id and a.event_key != b.event_key


def test_warning_recovery_strict_boundary(engine):
    a, = run(engine,[85]*3)
    assert not run(engine,[80]*4,3)
    assert not run(engine,[79,79],7)
    b, = frame(engine,9,79)
    assert b.event_type == EventType.RECOVERY and b.severity == Severity.NORMAL
    assert b.previous_severity == Severity.WARNING and b.threshold == 80
    assert a.episode_id == b.episode_id and b.observed_span_seconds == 7
    assert not engine.active_alerts()


def test_critical_downgrade_strict_boundary(engine):
    a, = run(engine,[95]*3)
    assert not run(engine,[90]*4,3)
    b, = run(engine,[89]*3,7)
    assert b.event_type == EventType.SEVERITY_CHANGE and b.severity == Severity.WARNING
    assert b.threshold == 90 and a.episode_id == b.episode_id


def test_critical_direct_recovery(engine):
    a, = run(engine,[95]*3)
    b, = run(engine,[79]*3,3)
    assert b.event_type == EventType.RECOVERY and b.previous_severity == Severity.CRITICAL
    assert b.episode_id == a.episode_id


def test_new_episode_after_recovery(engine):
    a,b,c = run(engine,[90]*3+[70]*3+[90]*3)
    assert a.episode_id == b.episode_id != c.episode_id
    assert len({e.event_key for e in (a,b,c)}) == 3


@pytest.mark.parametrize('bad',[None,True,False,'90',float('nan'),float('inf'),float('-inf'),-1,101,object()])
def test_invalid_breaks_streak(engine,bad):
    assert not run(engine,[90,90,bad,90,90])
    assert engine.counters.invalid_observations == 1
    assert len(frame(engine,5,90)) == 1


def test_invalid_retains_active_and_resets_recovery(engine):
    run(engine,[90]*3)
    assert not run(engine,[70,70,None],3)
    active, = engine.active_alerts()
    assert active.last_value == 70 and not active.data_available
    assert not run(engine,[70,70],6)
    assert frame(engine,8,70)[0].event_type == EventType.RECOVERY


def test_missing_scalar_retains_active(engine):
    run(engine,[90]*3)
    assert not engine.evaluate('cpu',{},observed_at=BASE,monotonic_time=3)
    assert engine.counters.missing_observations == 1
    assert not engine.active_alerts()[0].data_available
    assert not run(engine,[70,70],4)
    assert frame(engine,6,70)


def test_missing_scalar_without_state(engine):
    engine.evaluate('cpu',{},observed_at=BASE,monotonic_time=0)
    assert engine.counters.missing_observations == 1


def test_duplicate_and_out_of_order_frames(engine):
    assert not frame(engine,1,90)
    assert not frame(engine,1,90)
    assert not frame(engine,0,0)
    assert not frame(engine,2,90)
    assert frame(engine,3,90)
    assert engine.counters.ignored_frames == 2
    assert engine.counters.accepted_frames == 3


def test_gap_resets_streak(engine):
    assert not run(engine,[90,90])
    assert not run(engine,[90,90],5)
    assert engine.counters.gap_resets == 1
    assert frame(engine,7,90)


def test_gap_boundary(engine):
    assert len(run(engine,[90,90,90],step=3)) == 1


def test_gap_retains_active(engine):
    run(engine,[90]*3)
    assert not run(engine,[70,70],3)
    assert not frame(engine,20,70)
    assert engine.active_alerts()[0].severity == Severity.WARNING
    assert not frame(engine,21,70)
    assert frame(engine,22,70)


def test_disk_fresh_frames_only(engine):
    key='C:\\'
    assert not frame(engine,0,95,'disk',key)
    for _ in range(20):
        assert not frame(engine,0,95,'disk',key)
    assert not frame(engine,10,95,'disk',key)
    assert frame(engine,20,95,'disk',key)
    assert engine.counters.ignored_frames == 20


def test_partitions_independent_and_missing(engine):
    for t in (0,10,20):
        ev=engine.evaluate('disk',{'C:':95,'D:':20},observed_at=BASE,monotonic_time=t)
    assert len(ev)==1 and ev[0].resource_key=='C:'
    engine.evaluate('disk',{'D:':20},observed_at=BASE,monotonic_time=30)
    assert not engine.active_alerts()[0].data_available
    assert engine.counters.missing_observations==1
    assert not run(engine,[70,70],40,'disk','C:',10)
    assert frame(engine,60,70,'disk','C:')


def test_resource_bound_and_reclaim():
    e=AlertService(1,max_disk_resources=1)
    e.evaluate('disk',{'A':90,'B':90},observed_at=BASE,monotonic_time=0)
    assert e.tracked_resources==1 and e.counters.rejected_resources==1
    e.evaluate('disk',{'B':90},observed_at=BASE,monotonic_time=10)
    assert e.tracked_resources==1
    assert not frame(e,20,90,'disk','B')
    assert frame(e,30,90,'disk','B')
    e.evaluate('disk',{'C':90},observed_at=BASE,monotonic_time=40)
    assert e.tracked_resources==1 and e.counters.rejected_resources==2
    assert not e.active_alerts()[0].data_available


def test_metrics_independent(engine):
    assert not run(engine,[90,90])
    assert len(run(engine,[90]*3,metric='ram'))==1
    assert frame(engine,2,90)
    assert {a.metric for a in engine.active_alerts()}=={'cpu','ram'}


def test_timezone_and_decimal(engine):
    tz=timezone(timedelta(hours=7))
    for t in range(3):
        ev=engine.evaluate('cpu',{'cpu':Decimal('85')},observed_at=BASE.astimezone(tz),monotonic_time=t)
    assert ev[0].created_at==BASE and ev[0].created_at.tzinfo is timezone.utc


def test_custom_rule():
    rules=default_rules(); rules['cpu']=AlertRule(70,90,confirmation_samples=1,hysteresis=2)
    e=AlertService(1,rules)
    assert frame(e,0,70)[0].severity==Severity.WARNING
    assert frame(e,1,90)[0].severity==Severity.CRITICAL
    assert frame(e,2,67)[0].severity==Severity.NORMAL


@pytest.mark.parametrize('args',[(85,85),(0,95),(85,101),(85,95,0),(85,95,True),(85,95,3,85),(85,95,3,0),(85,95,3,5,0),(float('nan'),95),(True,95)])
def test_invalid_rules(args):
    with pytest.raises(ValueError): AlertRule(*args)


@pytest.mark.parametrize('kwargs',[{'system_id':0},{'system_id':True},{'system_id':1,'max_disk_resources':0},{'system_id':1,'rules':{} }])
def test_invalid_constructor(kwargs):
    with pytest.raises(ValueError): AlertService(**kwargs)


@pytest.mark.parametrize('metric,obs,dt,t', [('foo',{},BASE,0),('cpu',{'ram':80},BASE,0),('disk',{'':90},BASE,0),('cpu',{'cpu':90},BASE.replace(tzinfo=None),0),('cpu',{'cpu':90},BASE,-1),('cpu',{'cpu':90},BASE,float('nan'))])
def test_invalid_frame_is_atomic(engine,metric,obs,dt,t):
    with pytest.raises(ValueError): engine.evaluate(metric,obs,observed_at=dt,monotonic_time=t)
    assert engine.counters.accepted_frames==0 and engine.tracked_resources==0
