
from threading import Event
from unittest.mock import MagicMock

from services.database_writer import DatabaseWriter


def test_initial_state():

    writer = DatabaseWriter(
        repository=MagicMock()
    )

    stats = writer.get_statistics()

    assert stats["successful_writes"] == 0
    assert stats["failed_writes"] == 0
    assert stats["pending_snapshots"] == 0
    assert writer.is_running() is False


def test_start_and_stop():

    writer = DatabaseWriter(
        repository=MagicMock()
    )

    writer.start()

    try:
        assert writer.is_running() is True

        thread = writer._thread

        writer.start()

        assert writer._thread is thread

    finally:
        stopped = writer.stop()

    assert stopped is True
    assert writer.is_running() is False


def test_submit_without_start():

    writer = DatabaseWriter(
        repository=MagicMock()
    )

    assert writer.submit({}) is False


def test_successful_write():

    repository = MagicMock()
    repository.save_snapshot.return_value = 1

    writer = DatabaseWriter(repository=repository)

    writer.start()

    try:
        assert writer.submit({"cpu": 20}) is True

    finally:
        stopped = writer.stop()

    stats = writer.get_statistics()

    assert stopped is True
    assert stats["submitted_snapshots"] == 1
    assert stats["successful_writes"] == 1
    assert stats["failed_writes"] == 0
    assert stats["last_snapshot_id"] == 1

    repository.save_snapshot.assert_called_once_with(
        {"cpu": 20}
    )


def test_failed_write():

    repository = MagicMock()

    repository.save_snapshot.side_effect = (
        RuntimeError("Database unavailable")
    )

    writer = DatabaseWriter(repository=repository)

    writer.start()

    try:
        assert writer.submit({}) is True

    finally:
        stopped = writer.stop()

    stats = writer.get_statistics()

    assert stopped is True
    assert stats["successful_writes"] == 0
    assert stats["failed_writes"] == 1

    assert "Database unavailable" in stats["last_error"]


def test_flush_pending_snapshots():

    repository = MagicMock()
    repository.save_snapshot.return_value = 1

    writer = DatabaseWriter(repository=repository)

    writer.start()

    try:

        for i in range(5):
            assert writer.submit({"sample": i})

    finally:
        stopped = writer.stop()

    stats = writer.get_statistics()

    assert stopped is True
    assert stats["successful_writes"] == 5
    assert stats["pending_snapshots"] == 0


def test_queue_full():

    entered = Event()
    release = Event()

    def slow_write(snapshot):

        entered.set()

        if not release.wait(timeout=5):
            raise TimeoutError("Test timeout")

        return 1

    repository = MagicMock()
    repository.save_snapshot.side_effect = slow_write

    writer = DatabaseWriter(
        repository=repository,
        queue_size=1
    )

    writer.start()

    try:

        assert writer.submit({"sample": 1})
        assert entered.wait(timeout=3)

        assert writer.submit({"sample": 2})

        assert writer.submit({"sample": 3}) is False

        stats = writer.get_statistics()

        assert stats["dropped_snapshots"] == 1

    finally:
        release.set()
        stopped = writer.stop()

    assert stopped is True


def test_snapshot_is_copied():

    entered = Event()
    release = Event()
    received = []

    def save(snapshot):

        entered.set()

        if not release.wait(timeout=5):
            raise TimeoutError("Test timeout")

        received.append(snapshot)

        return 1

    repository = MagicMock()
    repository.save_snapshot.side_effect = save

    writer = DatabaseWriter(repository=repository)

    snapshot = {
        "cpu": {"usage_percent": 20}
    }

    writer.start()

    try:

        assert writer.submit(snapshot)
        assert entered.wait(timeout=3)

        snapshot["cpu"]["usage_percent"] = 90

    finally:

        release.set()
        stopped = writer.stop()

    assert stopped is True
    assert received[0]["cpu"]["usage_percent"] == 20


def test_submit_after_stop():

    writer = DatabaseWriter(
        repository=MagicMock()
    )

    writer.start()
    assert writer.stop() is True

    assert writer.submit({}) is False
