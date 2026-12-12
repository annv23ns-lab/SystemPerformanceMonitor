from threading import Event
from unittest.mock import MagicMock, patch

import pytest
from mysql.connector import errors
from database.connection import DatabaseConnection, RetryableConnectionError
from services.database_writer import DatabaseWriter


def test_connection_acquisition_is_retryable():
    with patch.object(DatabaseConnection, 'get_connection', side_effect=errors.InterfaceError("Can't connect (2003 (HY000))")):
        with pytest.raises(RetryableConnectionError):
            with DatabaseConnection.transaction():
                pytest.fail('Transaction must not begin')


def test_commit_error_is_not_retryable():
    conn = MagicMock()
    conn.commit.side_effect = errors.OperationalError('Lost connection', errno=2013)
    with patch.object(DatabaseConnection, 'get_connection', return_value=conn):
        with pytest.raises(errors.OperationalError):
            with DatabaseConnection.transaction():
                pass
    conn.rollback.assert_called_once()


def test_cleanup_error_after_confirmed_commit():
    conn = MagicMock()
    conn.close.side_effect = RuntimeError('cleanup error')
    with patch.object(DatabaseConnection, 'get_connection', return_value=conn):
        with DatabaseConnection.transaction():
            pass
    conn.commit.assert_called_once()


def test_retry_recovers_fifo():
    repo = MagicMock()
    repo.save_snapshot.side_effect = [RetryableConnectionError('offline'), 1, 2]
    writer = DatabaseWriter(repo, retry_window=1, initial_retry_delay=.01, max_retry_delay=.02)
    writer.start()
    try:
        assert writer.submit({'sample': 1})
        assert writer.submit({'sample': 2})
    finally:
        assert writer.stop()
    stats = writer.get_statistics()
    assert stats['successful_writes'] == 2
    assert stats['failed_writes'] == 0
    assert stats['retry_attempts'] == 1
    assert stats['recovered_snapshots'] == 1
    assert stats['in_flight_snapshots'] == stats['pending_snapshots'] == 0
    assert stats['last_error'] is None
    assert [c.args[0]['sample'] for c in repo.save_snapshot.call_args_list] == [1, 1, 2]


def test_permanent_error_not_retried():
    repo = MagicMock()
    repo.save_snapshot.side_effect = errors.OperationalError('Unknown commit outcome', errno=2013)
    writer = DatabaseWriter(repo)
    writer.start()
    try:
        assert writer.submit({})
    finally:
        assert writer.stop()
    assert writer.get_statistics()['failed_writes'] == 1
    assert writer.get_statistics()['retry_attempts'] == 0
    repo.save_snapshot.assert_called_once_with({})


def test_shutdown_deadline_accounts_for_queue():
    repo = MagicMock()
    entered = Event()
    def unavailable(snapshot):
        entered.set()
        raise RetryableConnectionError('offline')
    repo.save_snapshot.side_effect = unavailable
    writer = DatabaseWriter(repo, retry_window=10, initial_retry_delay=.02, max_retry_delay=.04, shutdown_grace=.15)
    writer.start()
    try:
        assert writer.submit({'sample': 1})
        assert entered.wait(2)
        assert writer.submit({'sample': 2})
    finally:
        assert writer.stop(timeout=2)
    stats = writer.get_statistics()
    assert stats['failed_writes'] == 2
    assert stats['pending_snapshots'] == stats['in_flight_snapshots'] == 0
    assert stats['retry_attempts'] > 0
