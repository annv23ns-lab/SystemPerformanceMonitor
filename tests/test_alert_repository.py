from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from database.alert_repository import AlertRepository, EventIdentityConflict, _payload
from services.alert_service import AlertEvent, EventType, Severity


@pytest.fixture
def event():
    return AlertEvent(uuid4().hex, uuid4().hex, 1, 'cpu', 'cpu',
                      EventType.ACTIVATION, Severity.WARNING, Severity.NORMAL,
                      90.0, 85.0, datetime(2026, 12, 12, 12, 0, 0, 123456, tzinfo=timezone.utc), 0.0)


@pytest.fixture
def db():
    conn = MagicMock()
    cur = conn.cursor.return_value
    @contextmanager
    def transaction():
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    return AlertRepository(transaction), conn, cur


def row(event, **extra):
    return {**_payload(event), 'event_id': 42, 'acknowledged_at': None, **extra}


def test_save_and_replay(db, event):
    repo, conn, cur = db
    cur.fetchone.return_value = row(event, acknowledged_at=event.created_at.replace(tzinfo=None))
    assert repo.save_event(event) == repo.save_event(event) == 42
    assert conn.commit.call_count == 2
    assert cur.close.call_count == 2
    sql, params = cur.execute.call_args_list[0].args
    assert 'ON DUPLICATE KEY UPDATE event_id = event_id' in sql
    assert 'acknowledged_at' not in sql
    assert params == tuple(_payload(event).values())


def test_batch_order_and_duplicate(db, event):
    repo, conn, cur = db
    a = replace(event, event_key='a'*32)
    b = replace(event, event_key='b'*32)
    cur.fetchone.side_effect = [row(a, event_id=1), row(b, event_id=2)]
    assert repo.save_events([b, a, b]) == [2, 1, 2]
    conn.commit.assert_called_once()
    assert cur.execute.call_count == 4


def test_conflicting_stored_event_rolls_back(db, event):
    repo, conn, cur = db
    cur.fetchone.return_value = row(event, metric_value=99.0)
    with pytest.raises(EventIdentityConflict):
        repo.save_event(event)
    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()
    cur.close.assert_called_once()


def test_conflicting_batch_before_io(db, event):
    repo, conn, _ = db
    with pytest.raises(EventIdentityConflict):
        repo.save_events([event, replace(event, metric_value=88)])
    conn.cursor.assert_not_called()


def test_batch_failure_rolls_back(db, event):
    repo, conn, cur = db
    a = replace(event, event_key='a'*32)
    b = replace(event, event_key='b'*32)
    cur.fetchone.side_effect = [row(a), None]
    with pytest.raises(EventIdentityConflict):
        repo.save_events([a,b])
    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()


def test_empty_and_oversize_batch(db, event):
    repo, conn, _ = db
    assert repo.save_events([]) == []
    with pytest.raises(ValueError):
        repo.save_events([event] * 257)
    conn.cursor.assert_not_called()


@pytest.mark.parametrize('changes', [
    {'event_key':'bad'}, {'episode_id':'X'*32}, {'system_id':True},
    {'system_id':0}, {'metric':'gpu'}, {'resource_key':'disk'},
    {'resource_key':''}, {'metric_value':True}, {'metric_value':float('nan')},
    {'metric_value':101}, {'threshold':-1}, {'observed_span_seconds':-1},
    {'created_at':datetime(2026,12,12)}, {'severity':Severity.NORMAL},
    {'previous_severity':Severity.CRITICAL}, {'event_type':EventType.RECOVERY},
])
def test_invalid_event_before_io(db, event, changes):
    repo, conn, _ = db
    with pytest.raises(ValueError):
        repo.save_event(replace(event, **changes))
    conn.cursor.assert_not_called()


def test_timezone_and_microseconds(event):
    shifted = event.created_at.astimezone(timezone(timedelta(hours=7)))
    assert _payload(replace(event, created_at=shifted))['created_at'] == datetime(2026,12,12,12,0,0,123456)


def test_disk_resource_key(event):
    assert _payload(replace(event, metric='disk', resource_key='C:\\'))['resource_key'] == 'C:\\'


def test_query_filters_and_parameterization(db, event):
    repo, _, cur = db
    cur.fetchall.return_value = [row(event)]
    start = event.created_at - timedelta(hours=1)
    assert repo.get_events(1,start,event.created_at,metric='cpu',severity='warning',episode_id=event.episode_id,limit=10) == [row(event)]
    sql, params = cur.execute.call_args.args
    assert 'ORDER BY created_at DESC, event_id DESC LIMIT %s' in sql
    assert all(f'{f} = %s' in sql for f in ('metric','severity','episode_id','system_id'))
    assert params == (1,start.replace(tzinfo=None),event.created_at.replace(tzinfo=None),'cpu','warning',event.episode_id,10)


@pytest.mark.parametrize('kwargs', [{'limit':0},{'limit':1001},{'limit':True},{'metric':'gpu'},{'severity':'unknown'},{'episode_id':'bad'}])
def test_bad_filters(db, event, kwargs):
    repo, conn, _ = db
    with pytest.raises(ValueError):
        repo.get_events(1,event.created_at,event.created_at,**kwargs)
    conn.cursor.assert_not_called()


def test_reversed_range(db, event):
    repo, conn, _ = db
    with pytest.raises(ValueError):
        repo.get_events(1,event.created_at,event.created_at-timedelta(seconds=1))
    conn.cursor.assert_not_called()


def test_get_event_and_missing(db, event):
    repo, _, cur = db
    cur.fetchone.side_effect = [row(event), None]
    assert repo.get_event(1,event.event_key) == row(event)
    assert repo.get_event(2,event.event_key) is None
    assert cur.execute.call_args.args[1] == (2,event.event_key)


def test_acknowledge_once(db, event):
    repo, conn, cur = db
    acked = row(event, acknowledged_at=event.created_at.replace(tzinfo=None))
    cur.fetchone.side_effect = [row(event), acked, acked]
    assert repo.acknowledge(1,event.event_key) == acked
    assert repo.acknowledge(1,event.event_key) == acked
    updates = [c for c in cur.execute.call_args_list if c.args[0].startswith('UPDATE')]
    assert len(updates) == 1
    assert 'UTC_TIMESTAMP(6)' in updates[0].args[0]
    assert updates[0].args[1] == (1,event.event_key)
    assert conn.commit.call_count == 2


def test_acknowledge_missing(db, event):
    repo, _, cur = db
    cur.fetchone.return_value = None
    assert repo.acknowledge(1,event.event_key) is None
    assert cur.execute.call_count == 1


def test_acknowledge_recovery_rejected(db, event):
    repo, conn, cur = db
    recovery = replace(event, event_type=EventType.RECOVERY, severity=Severity.NORMAL, previous_severity=Severity.WARNING)
    cur.fetchone.return_value = row(recovery)
    with pytest.raises(ValueError):
        repo.acknowledge(1,event.event_key)
    conn.rollback.assert_called_once()
    assert cur.execute.call_count == 1


def test_system_lookup(db):
    repo, _, cur = db
    cur.fetchone.side_effect = [{'system_id':1},None]
    assert repo.get_system_id('desktop') == 1
    assert repo.get_system_id('other') is None
    assert cur.execute.call_args.args[1] == ('other',)


def test_acquisition_failure_no_replay(event):
    transaction = MagicMock(side_effect=ConnectionError('offline'))
    with pytest.raises(ConnectionError):
        AlertRepository(transaction).save_event(event)
    transaction.assert_called_once()


def test_execution_failure_no_replay(db, event):
    repo, conn, cur = db
    cur.execute.side_effect = RuntimeError('query failed')
    with pytest.raises(RuntimeError):
        repo.save_event(event)
    cur.execute.assert_called_once()
    conn.rollback.assert_called_once()
    cur.close.assert_called_once()


def test_commit_failure_propagates(db, event):
    repo, conn, cur = db
    cur.fetchone.return_value = row(event)
    conn.commit.side_effect = RuntimeError('unknown commit outcome')
    with pytest.raises(RuntimeError):
        repo.save_event(event)
    conn.commit.assert_called_once()
    conn.rollback.assert_called_once()
    assert cur.execute.call_count == 2
