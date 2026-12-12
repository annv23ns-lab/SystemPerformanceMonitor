"""Deterministic alert simulation; no real workload, sleep, GUI or database."""
from datetime import datetime, timedelta, timezone
from services.alert_service import AlertService, EventType, Severity


def main():
    engine = AlertService(1)
    base = datetime(2026, 12, 12, tzinfo=timezone.utc)
    events = []
    print('THRESHOLD ALERT ENGINE SIMULATION (NO DATABASE WRITES)')
    for t, value in enumerate([40, 100, 40, 85, 95, 95, 95, 97, 90, 89, 89, 89, 80, 79, 79, 79]):
        new = engine.evaluate('cpu', {'cpu': value}, observed_at=base+timedelta(seconds=t), monotonic_time=t)
        events.extend(new)
        print(f't={t:02d}s CPU={value:3d}%  '+', '.join(f'{e.event_type}: {e.previous_severity} -> {e.severity}' for e in new))
    expected = [(EventType.ACTIVATION, Severity.WARNING), (EventType.SEVERITY_CHANGE, Severity.CRITICAL),
                (EventType.SEVERITY_CHANGE, Severity.WARNING), (EventType.RECOVERY, Severity.NORMAL)]
    assert [(e.event_type,e.severity) for e in events] == expected
    assert len({e.episode_id for e in events}) == 1
    assert not engine.active_alerts()
    print('\nCPU transitions: PASS (4 events, one episode)')
    for t in [0]*10+[10,20]:
        new = engine.evaluate('disk', {'C:\\': 95, 'D:\\': 40}, observed_at=base+timedelta(seconds=t), monotonic_time=t)
        if new:
            assert len(new)==1 and t==20 and new[0].resource_key=='C:\\'
            events.extend(new)
    assert engine.counters.ignored_frames == 9
    assert len(events)==5 and len(engine.active_alerts())==1
    print('Disk cached-frame deduplication: PASS (9 duplicate frames ignored)')
    engine.evaluate('disk', {'D:\\': 40}, observed_at=base+timedelta(seconds=30), monotonic_time=30)
    assert not engine.active_alerts()[0].data_available
    print('Missing partition retains active alert: PASS')
    print('Counters:',engine.counters)
    print('Simulation completed successfully.')


if __name__=='__main__':
    main()
