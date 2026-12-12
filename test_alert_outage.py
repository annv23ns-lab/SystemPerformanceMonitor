"""Opt-in local MySQL outage test. Service control is manual, never automated."""
import argparse
import os
from datetime import datetime, timezone
from time import monotonic, sleep
from uuid import uuid4

from database.connection import DatabaseConnection
from database.alert_repository import AlertRepository
from services.alert_runtime import AlertRuntime
from test_realtime_alerts import frame


def wait_for(predicate, seconds):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        if predicate():
            return True
        sleep(.1)
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-test-writes', action='store_true')
    if not parser.parse_args().allow_test_writes:
        parser.error('Explicit --allow-test-writes required')
    if os.getenv('DB_HOST', '127.0.0.1').lower() not in ('localhost', '127.0.0.1', '::1'):
        raise RuntimeError('Only a local MySQL instance is permitted')
    with DatabaseConnection.transaction() as conn:
        cur = conn.cursor()
        try:
            cur.execute('SELECT DATABASE()')
            if cur.fetchone()[0] != 'system_performance_monitor':
                raise RuntimeError('Unexpected schema; no test writes')
        finally:
            cur.close()
    repo = AlertRepository()
    host = 'spm-test-alert-outage-' + uuid4().hex
    system = dict(hostname=host, os='synthetic', os_release='test',
                  os_version='test', architecture='test', processor='test')
    runtime = AlertRuntime(system)
    events = []
    sid = None
    print('Synthetic hostname:', host, flush=True)
    print('Use a second Administrator PowerShell; do not stop shared MySQL.', flush=True)
    try:
        runtime.start()
        if not wait_for(lambda: runtime.writer.system_id is not None, 20):
            raise RuntimeError('Registration timeout: ' + str(runtime.get_statistics()))
        sid = runtime.writer.system_id
        print('Registration PASS:', sid, flush=True)
        input('Stop MySQL84 in admin terminal, verify Stopped, then press Enter here: ')
        base = datetime.now(timezone.utc)
        for t in range(3):
            events.extend(runtime.observe(frame(base, t, 90, 20)))
        if len(events) != 1 or events[0].metric != 'cpu':
            raise RuntimeError('Unexpected generated events: ' + repr(events))
        print('Synthetic CPU warning:', events[0].event_key, flush=True)
        observed = wait_for(lambda: runtime.get_statistics()['status'] == 'retrying' or runtime.get_statistics()['successful_writes'] > 0 or runtime.get_statistics()['failed_writes'] > 0, 15)
        offline = runtime.get_statistics()
        print('OFFLINE STATISTICS:', offline, flush=True)
        print('START MySQL84 NOW in admin terminal; verify Running.', flush=True)
        input('After service is Running, press Enter here: ')
        if not observed or offline['status'] != 'retrying' or offline['in_flight_events'] != 1 or offline['successful_writes'] != 0:
            raise RuntimeError('Retry path was not demonstrated; test not accepted')
        if not wait_for(lambda: runtime.get_statistics()['successful_writes'] + runtime.get_statistics()['failed_writes'] >= 1, 60):
            raise RuntimeError('Recovery timeout')
        after = runtime.get_statistics()
        print('RECOVERED STATISTICS:', after, flush=True)
        if not (after['successful_writes'] == 1 and after['recovered_events'] == 1 and after['retry_attempts'] >= 1 and after['failed_writes'] == after['dropped_events'] == after['pending_events'] == after['in_flight_events'] == after['evaluation_errors'] == 0):
            raise RuntimeError('Unexpected recovery counters')
        row = repo.get_event(sid, events[0].event_key)
        if row is None or row['metric'] != 'cpu' or row['severity'] != 'warning':
            raise RuntimeError('Committed readback mismatch')
        print('Retry and committed readback: PASS', flush=True)
    finally:
        # If interrupted while offline, restore MySQL manually before cleanup.
        if not runtime.stop(20):
            raise RuntimeError('Writer still running; cleanup skipped. Host: ' + host)
        print('FINAL STATISTICS:', runtime.get_statistics(), flush=True)
        try:
            with DatabaseConnection.transaction() as conn:
                cur = conn.cursor()
                try:
                    cur.execute('SELECT system_id FROM systems WHERE hostname=%s FOR UPDATE', (host,))
                    result = cur.fetchone()
                    if result is not None:
                        test_id = result[0]
                        if sid is not None and test_id != sid:
                            raise RuntimeError('System identity mismatch')
                        cur.execute('SELECT COUNT(*) FROM monitoring_snapshots WHERE system_id=%s', (test_id,))
                        if cur.fetchone()[0]:
                            raise RuntimeError('Unexpected snapshots: cleanup refused')
                        cur.execute('SELECT event_key FROM alert_events WHERE system_id=%s', (test_id,))
                        if not {r[0] for r in cur.fetchall()} <= {e.event_key for e in events}:
                            raise RuntimeError('Unexpected event keys: cleanup refused')
                        cur.execute('DELETE FROM systems WHERE system_id=%s AND hostname=%s', (test_id, host))
                finally:
                    cur.close()
            if repo.get_system_id(host) is not None:
                raise RuntimeError('Cleanup verification failed')
            print('Synthetic cleanup: PASS', flush=True)
        except Exception:
            print('Restore MySQL if needed; cleanup unverified. Synthetic hostname:', host, flush=True)
            raise
    print('Local MySQL outage integration: PASS')


if __name__ == '__main__':
    main()
