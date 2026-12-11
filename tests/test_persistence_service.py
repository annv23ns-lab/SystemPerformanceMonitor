
import pytest

from unittest.mock import MagicMock

from services.persistence_service import (
    PersistenceService
)


def test_invalid_interval():

    with pytest.raises(ValueError):
        PersistenceService(interval=0)


def test_initial_statistics():

    service = PersistenceService(
        repository=MagicMock()
    )

    statistics = service.get_statistics()

    assert statistics["successful_writes"] == 0
    assert statistics["failed_writes"] == 0
    assert statistics["last_snapshot_id"] is None
    assert statistics["average_write_time_ms"] == 0


def test_successful_write():

    repository = MagicMock()
    repository.save_snapshot.return_value = 1

    service = PersistenceService(
        repository=repository,
        interval=5
    )

    snapshot = {"cpu": {"usage_percent": 20}}

    result = service.save_if_due(snapshot)

    assert result == 1
    assert service.successful_writes == 1
    assert service.failed_writes == 0
    assert service.last_snapshot_id == 1

    repository.save_snapshot.assert_called_once_with(
        snapshot
    )


def test_skip_before_interval():

    repository = MagicMock()
    repository.save_snapshot.return_value = 1

    service = PersistenceService(
        repository=repository,
        interval=5
    )

    service.save_if_due({})
    result = service.save_if_due({})

    assert result is None
    assert repository.save_snapshot.call_count == 1


def test_failed_write():

    repository = MagicMock()

    repository.save_snapshot.side_effect = (
        RuntimeError("Write failed")
    )

    service = PersistenceService(
        repository=repository
    )

    result = service.save_if_due({})

    assert result is None
    assert service.successful_writes == 0
    assert service.failed_writes == 1
    assert "Write failed" in service.last_error


def test_statistics_after_write():

    repository = MagicMock()
    repository.save_snapshot.return_value = 5

    service = PersistenceService(
        repository=repository
    )

    service.save_if_due({})

    statistics = service.get_statistics()

    assert statistics["successful_writes"] == 1
    assert statistics["last_snapshot_id"] == 5
    assert statistics["average_write_time_ms"] >= 0
    assert statistics["last_error"] is None
