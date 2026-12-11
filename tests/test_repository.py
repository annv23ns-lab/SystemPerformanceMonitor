
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from database.repository import MonitoringRepository
from database.connection import DatabaseConnection


@pytest.fixture
def repository():
    return MonitoringRepository()


def test_datetime_none(repository):

    assert repository.to_mysql_datetime(None) is None


def test_datetime_timestamp(repository):

    result = repository.to_mysql_datetime(0)

    assert result == datetime(1970, 1, 1)


def test_datetime_string(repository):

    result = repository.to_mysql_datetime(
        "2026-12-11T20:00:00+07:00"
    )

    assert result == datetime(2026, 12, 11, 13, 0)


def test_datetime_object(repository):

    value = datetime(
        2026, 12, 11, 13, 0,
        tzinfo=timezone.utc
    )

    result = repository.to_mysql_datetime(value)

    assert result == datetime(2026, 12, 11, 13, 0)
    assert result.tzinfo is None


def test_save_system(repository):

    cursor = MagicMock()
    cursor.lastrowid = 1

    system = {
        "hostname": "TEST-PC",
        "os": "Windows",
        "os_release": "11",
        "os_version": "10.0",
        "architecture": "AMD64",
        "processor": "Intel"
    }

    result = repository.save_system(cursor, system)

    assert result == 1

    cursor.execute.assert_called_once()

    sql, params = cursor.execute.call_args.args

    assert "ON DUPLICATE KEY UPDATE" in sql
    assert params[0] == "TEST-PC"


def test_save_cpu(repository):

    cursor = MagicMock()

    cpu = {
        "physical_cores": 8,
        "logical_cores": 16,
        "usage_percent": 25.5,
        "per_core_usage": [20, 30],
        "frequency": {
            "current": 2496,
            "min": 800,
            "max": 4200
        }
    }

    repository.save_cpu(cursor, 1, cpu)

    cursor.execute.assert_called_once()

    sql, params = cursor.execute.call_args.args

    assert "INSERT INTO cpu_metrics" in sql
    assert params[0] == 1
    assert params[3] == 25.5


def test_save_memory(repository):

    cursor = MagicMock()

    memory = {
        "ram": {
            "total": 16000,
            "used": 8000,
            "available": 8000,
            "free": 8000,
            "usage_percent": 50
        },
        "swap": {
            "total": 4000,
            "used": 1000,
            "free": 3000,
            "usage_percent": 25
        }
    }

    repository.save_memory(cursor, 1, memory)

    cursor.execute.assert_called_once()

    sql, params = cursor.execute.call_args.args

    assert "INSERT INTO memory_metrics" in sql
    assert params[5] == 50
    assert params[9] == 25


def test_save_disk(repository):

    cursor = MagicMock()

    disk = {
        "partitions": [
            {
                "device": "C:",
                "mountpoint": "C:\\",
                "filesystem": "NTFS",
                "total": 1000,
                "used": 600,
                "free": 400,
                "usage_percent": 60
            }
        ]
    }

    repository.save_disk(cursor, 1, disk)

    cursor.executemany.assert_called_once()

    sql, rows = cursor.executemany.call_args.args

    assert "INSERT INTO disk_metrics" in sql
    assert len(rows) == 1
    assert rows[0][-1] == 60


def test_save_empty_disk(repository):

    cursor = MagicMock()

    repository.save_disk(
        cursor, 1, {"partitions": []}
    )

    cursor.executemany.assert_not_called()


def test_save_disk_io(repository):

    cursor = MagicMock()

    io = {
        "read_speed": 100,
        "write_speed": 200,
        "read_count": 10,
        "write_count": 20,
        "total_read": 1000,
        "total_write": 2000
    }

    repository.save_disk_io(cursor, 1, io)

    cursor.execute.assert_called_once()

    sql, params = cursor.execute.call_args.args

    assert "INSERT INTO disk_io_metrics" in sql
    assert params == (
        1, 100, 200, 10, 20, 1000, 2000
    )


def test_save_network(repository):

    cursor = MagicMock()

    network = {
        "upload_speed": 100,
        "download_speed": 200,
        "total_sent": 1000,
        "total_received": 2000,
        "packets_sent": 10,
        "packets_received": 20
    }

    repository.save_network(cursor, 1, network)

    cursor.execute.assert_called_once()

    sql, params = cursor.execute.call_args.args

    assert "INSERT INTO network_metrics" in sql
    assert params == (
        1, 100, 200, 1000, 2000, 10, 20
    )


def test_duplicate_processes(repository):

    cursor = MagicMock()

    process = {
        "pid": 100,
        "name": "python.exe",
        "cpu_percent": 15,
        "memory_percent": 5,
        "memory_rss": 1024,
        "status": "running",
        "threads": 4,
        "create_time": 0
    }

    repository.save_processes(
        cursor,
        1,
        {
            "top_cpu": [process],
            "top_memory": [process]
        }
    )

    cursor.executemany.assert_called_once()

    sql, rows = cursor.executemany.call_args.args

    assert len(rows) == 1
    assert rows[0][-2] is True
    assert rows[0][-1] is True


def test_save_empty_processes(repository):

    cursor = MagicMock()

    repository.save_processes(
        cursor,
        1,
        {
            "top_cpu": [],
            "top_memory": []
        }
    )

    cursor.executemany.assert_not_called()


def test_save_snapshot_record(repository):

    cursor = MagicMock()
    cursor.lastrowid = 10

    snapshot = {
        "timestamp": "2026-12-11T13:00:00+00:00",
        "system": {
            "boot_time": 0,
            "uptime_seconds": 3600
        },
        "collection_time_ms": 20,
        "process": {
            "total_processes": 300,
            "collected_processes": 290
        },
        "process_metadata": {
            "is_ready": False,
            "updated_at": None,
            "collection_time_ms": 0,
            "error": None
        },
        "module_collection_time_ms": {
            "cpu": 5
        }
    }

    result = repository.save_snapshot_record(
        cursor, 1, snapshot
    )

    assert result == 10

    cursor.execute.assert_called_once()


def test_save_snapshot(repository):

    connection = MagicMock()
    cursor = connection.cursor.return_value
    cursor.lastrowid = 1

    snapshot = {
        "system": {},
        "cpu": {},
        "memory": {},
        "disk": {"io": {}},
        "network": {"io": {}},
        "process": {}
    }

    methods = [
        "save_system",
        "save_snapshot_record",
        "save_cpu",
        "save_memory",
        "save_disk",
        "save_disk_io",
        "save_network",
        "save_processes"
    ]

    with patch.multiple(
        repository,
        **{name: MagicMock(return_value=1)
           for name in methods}
    ):

        with patch.object(
            DatabaseConnection,
            "get_connection",
            return_value=connection
        ):

            result = repository.save_snapshot(snapshot)

        assert result == 1

        for name in methods:
            getattr(repository, name).assert_called_once()

    connection.commit.assert_called_once()
    connection.close.assert_called_once()
    cursor.close.assert_called_once()


def test_snapshot_rollback(repository):

    connection = MagicMock()

    with patch.object(
        DatabaseConnection,
        "get_connection",
        return_value=connection
    ):

        with patch.object(
            repository,
            "save_system",
            side_effect=RuntimeError("Write failed")
        ):

            with pytest.raises(RuntimeError):
                repository.save_snapshot(
                    {"system": {}}
                )

    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    connection.close.assert_called_once()

    connection.cursor.return_value.close.assert_called_once()
