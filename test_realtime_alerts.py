"""Explicit opt-in commit/readback test; writes only a unique synthetic system.

Run with app closed: python test_realtime_alerts.py --allow-test-writes
No load generation, no writes to existing monitoring systems/snapshots.
"""
import argparse
from datetime import datetime, timedelta, timezone
from time import monotonic, sleep
from uuid import uuid4

from database.alert_repository import AlertRepository
from services.alert_runtime import AlertRuntime


def wait_until(predicate, timeout=25):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if predicate():
            return
        sleep(.05)
    raise RuntimeError('Timed out waiting for worker')


def frame(base, t, cpu, disk):
    def stamp(n):
        return ((base + timedelta(seconds=n)).isoformat(), n)
    return {'cpu': {'usage_percent': cpu},
            'memory': {'ram': {'usage_percent': 30}, 'swap': {'total': 1, 'usage_percent': 0}},
            'disk': {'partitions': [{'mountpoint': 'TEST:', 'usage_percent': disk}]},
            'alert_source': {'cpu': stamp(t), 'memory': stamp(t), 'disk': stamp((t//10)*10)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-test-writes', action='store_true')
    args = parser.parse_args()
    if not args.allow_test_writes:
        parser.error('Explicit --allow-test-writes required; creates and cleans a synthetic system')
    from database.connection import DatabaseConnection
    with DatabaseConnection.transaction() as conn:
        cur=conn.cursor()
        try:
            cur.execute('SELECT DATABASE()')
            if cur.fetchone()[0] != 'system_performance_monitor':
                raise RuntimeError('Unexpected schema; refusing test writes')
        finally:
            cur.close()
    repo=AlertRepository()
    host='spm-test-alert-'+uuid4().hex
    system=dict(hostname=host, os='synthetic', os_release='test', os_version='test',
                architecture='test', processor='test')
    base=datetime.now(timezone.utc)
    runtime=AlertRuntime(system)
    events=[]
    print('Synthetic hostname:',host,flush=True)
    try:
        runtime.start()
        wait_until(lambda: runtime.writer.system_id is not None or not runtime.writer.get_statistics()['is_running'])
        system_id=runtime.writer.system_id
        if system_id is None:
            raise RuntimeError(f'Registration failed: {runtime.get_statistics()}')
        print('Background registration: PASS',system_id)
        cpu=[40,100,40,85,95,95,95,97,90,89,89,89,80,79,79,79]+[40]*5
        for t,value in enumerate(cpu):
            events.extend(runtime.observe(frame(base,t,value,99)))
        assert len(events)==5, events
        assert [e.event_type.value for e in events if e.metric=='cpu']==['activation','severity_change','severity_change','recovery']
        assert [e.metric for e in events].count('disk')==1
        print('CPU transitions and Disk cache: PASS')
        assert runtime.writer.submit(events[0]), 'Replay rejected'
        wait_until(lambda: runtime.get_statistics()['successful_writes']+runtime.get_statistics()['failed_writes']==6)
        stats=runtime.get_statistics()
        print('Writer statistics:',stats)
        assert stats['successful_writes']==6 and stats['failed_writes']==stats['dropped_events']==0
        assert stats['evaluation_errors']==0
        rows=repo.get_events(system_id,base-timedelta(seconds=1),base+timedelta(seconds=30))
        assert len(rows)==5 and {r['event_key'] for r in rows}=={e.event_key for e in events}
        print('Committed readback in separate transaction: PASS (5 unique rows, 6 successful submissions)')
    finally:
        if not runtime.stop(20):
            raise RuntimeError(f'Worker still running; cleanup skipped. Synthetic hostname: {host}')
        # Only remove the synthetic system created by this test. Refuse if any
        # unexpected snapshots/events exist for it. FK cascades test events only.
        with DatabaseConnection.transaction() as conn:
            cur=conn.cursor()
            try:
                cur.execute('SELECT system_id FROM systems WHERE hostname=%s FOR UPDATE',(host,))
                row=cur.fetchone()
                if row is not None:
                    sid=row[0]
                    cur.execute('SELECT COUNT(*) FROM monitoring_snapshots WHERE system_id=%s',(sid,))
                    if cur.fetchone()[0]:
                        raise RuntimeError('Unexpected snapshots: cleanup refused for '+host)
                    cur.execute('SELECT event_key FROM alert_events WHERE system_id=%s',(sid,))
                    if not {r[0] for r in cur.fetchall()} <= {e.event_key for e in events}:
                        raise RuntimeError('Unexpected event keys: cleanup refused for '+host)
                    cur.execute('DELETE FROM systems WHERE system_id=%s AND hostname=%s',(sid,host))
            finally:
                cur.close()
        assert repo.get_system_id(host) is None
        print('Synthetic system and alert rows cleanup: PASS')
    print('Realtime alert persistence integration completed.')


if __name__=='__main__':
    main()
