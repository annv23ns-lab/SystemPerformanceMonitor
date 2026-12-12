"""Opt-in MySQL integration test. Synthetic rows rolled back, no committed alerts."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from dataclasses import replace

from database.alert_repository import AlertRepository, EventIdentityConflict
from services.alert_service import AlertService


def run(system_id):
    from database.connection import DatabaseConnection
    engine = AlertService(system_id)
    start = datetime.now(timezone.utc) - timedelta(seconds=20)
    events = []
    for i, value in enumerate([40,100,40,85,95,95,95,97,90,89,89,89,80,79,79,79]):
        events.extend(engine.evaluate('cpu', {'cpu':value}, observed_at=start+timedelta(seconds=i), monotonic_time=float(i)))
    assert len(events) == 4
    assert len({e.episode_id for e in events}) == 1
    repo = AlertRepository()
    connection = DatabaseConnection.get_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute('SELECT DATABASE() AS schema_name, @@session.time_zone AS session_timezone')
            print('Database:', cursor.fetchone())
            cursor.execute('SELECT hostname FROM systems WHERE system_id = %s', (system_id,))
            if cursor.fetchone() is None:
                raise ValueError('System ID does not exist; no test rows written')
        finally:
            cursor.close()

        @contextmanager
        def rollback_only_transaction():
            # One real connection for all calls. The outer finally rolls it back.
            yield connection

        test_repo = AlertRepository(rollback_only_transaction)
        ids = test_repo.save_events(events)
        assert len(set(ids)) == 4
        print('Insert four events: PASS')
        assert test_repo.save_events(events) == ids
        print('Identical event replay: PASS')
        rows = test_repo.get_events(system_id,start,start+timedelta(seconds=20),episode_id=events[0].episode_id)
        assert len(rows) == 4
        assert [r['event_type'] for r in rows] == ['recovery','severity_change','severity_change','activation']
        assert len(test_repo.get_events(system_id,start,start+timedelta(seconds=20),episode_id=events[0].episode_id,severity='critical')) == 1
        print('Episode and severity filters: PASS')
        ack = test_repo.acknowledge(system_id,events[0].event_key)
        assert ack['acknowledged_at'] is not None
        assert test_repo.acknowledge(system_id,events[0].event_key)['acknowledged_at'] == ack['acknowledged_at']
        assert test_repo.save_event(events[0]) == ids[0]
        assert test_repo.get_event(system_id,events[0].event_key)['acknowledged_at'] == ack['acknowledged_at']
        print('Acknowledgement and replay preservation: PASS')
        try:
            test_repo.save_event(replace(events[0],metric_value=99.0))
        except EventIdentityConflict:
            print('Conflicting event identity rejected: PASS')
        else:
            raise AssertionError('Conflicting identity was accepted')
    finally:
        try:
            connection.rollback()
        finally:
            connection.close()
    for event in events:
        assert repo.get_event(system_id,event.event_key) is None
    print('Rollback verification (all four event keys absent): PASS')
    print('Integration completed; no synthetic alert rows committed. AUTO_INCREMENT gaps are possible.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--system-id',required=True,type=int)
    args = parser.parse_args()
    if args.system_id <= 0:
        parser.error('system-id must be positive')
    run(args.system_id)
