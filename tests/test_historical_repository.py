
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from database.connection import DatabaseConnection
from database.historical_repository import HistoricalRepository


START = datetime(2026, 12, 11, 0, 0)
END = datetime(2026, 12, 12, 0, 0)


@pytest.fixture
def repository():
    return HistoricalRepository()


def test_fetch_all(repository):

    connection = MagicMock()
    cursor = connection.cursor.return_value

    cursor.fetchall.return_value = [
        {"system_id": 1}
    ]

    with patch.object(
        DatabaseConnection,
        "get_connection",
        return_value=connection
    ):

        result = repository._fetch_all(
            "SELECT * FROM systems"
        )

    assert result == [{"system_id": 1}]

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_fetch_one(repository):

    connection = MagicMock()
    cursor = connection.cursor.return_value

    cursor.fetchone.return_value = {
        "total": 13
    }

    with patch.object(
        DatabaseConnection,
        "get_connection",
        return_value=connection
    ):

        result = repository._fetch_one(
            "SELECT COUNT(*) FROM systems"
        )

    assert result == {"total": 13}

    cursor.close.assert_called_once()


def test_get_systems(repository):

    with patch.object(
        repository,
        "_fetch_all",
        return_value=[{"system_id": 1}]
    ) as fetch:

        result = repository.get_systems()

    assert len(result) == 1

    assert "FROM systems" in fetch.call_args.args[0]


def test_latest_snapshot(repository):

    with patch.object(
        repository,
        "_fetch_one",
        return_value={"snapshot_id": 13}
    ) as fetch:

        result = repository.get_latest_snapshot(1)

    assert result["snapshot_id"] == 13

    sql, params = fetch.call_args.args

    assert "LIMIT 1" in sql
    assert params == (1,)


def test_snapshot_count(repository):

    with patch.object(
        repository,
        "_fetch_one",
        return_value={"total": 13}
    ):

        assert repository.get_snapshot_count(1) == 13


@pytest.mark.parametrize(
    "method,table",
    [
        ("get_cpu_history", "cpu_metrics"),
        ("get_memory_history", "memory_metrics"),
        ("get_disk_history", "disk_metrics"),
        ("get_network_history", "network_metrics"),
        ("get_process_history", "process_metrics")
    ]
)
def test_metric_history(repository, method, table):

    with patch.object(
        repository,
        "_fetch_all",
        return_value=[{"snapshot_id": 1}]
    ) as fetch:

        result = getattr(repository, method)(
            1, START, END
        )

    assert len(result) == 1

    sql, params = fetch.call_args.args

    assert table in sql
    assert "BETWEEN %s AND %s" in sql
    assert params == (1, START, END)


def test_disk_mountpoint_filter(repository):

    with patch.object(
        repository,
        "_fetch_all",
        return_value=[]
    ) as fetch:

        repository.get_disk_history(
            1, START, END,
            mountpoint="C:\\"
        )

    sql, params = fetch.call_args.args

    assert "d.mountpoint = %s" in sql

    assert params == (
        1, START, END, "C:\\"
    )


def test_process_name_filter(repository):

    with patch.object(
        repository,
        "_fetch_all",
        return_value=[]
    ) as fetch:

        repository.get_process_history(
            1, START, END,
            process_name="python.exe"
        )

    sql, params = fetch.call_args.args

    assert "p.name = %s" in sql

    assert params == (
        1, START, END, "python.exe"
    )


def test_empty_history(repository):

    with patch.object(
        repository,
        "_fetch_all",
        return_value=[]
    ):

        result = repository.get_cpu_history(
            1, START, END
        )

    assert result == []


def test_query_failure(repository):

    connection = MagicMock()
    cursor = connection.cursor.return_value

    cursor.execute.side_effect = RuntimeError(
        "Query failed"
    )

    with patch.object(
        DatabaseConnection,
        "get_connection",
        return_value=connection
    ):

        with pytest.raises(RuntimeError):

            repository._fetch_all(
                "SELECT * FROM systems"
            )

    cursor.close.assert_called_once()
    connection.rollback.assert_called_once()
    connection.close.assert_called_once()
