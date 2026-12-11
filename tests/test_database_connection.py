
import pytest

from unittest.mock import MagicMock, patch

from database.connection import DatabaseConnection


def test_get_connection():

    mock_pool = MagicMock()
    mock_connection = MagicMock()

    mock_pool.get_connection.return_value = (
        mock_connection
    )

    with patch.object(
        DatabaseConnection,
        "_pool",
        mock_pool
    ):

        connection = DatabaseConnection.get_connection()

        assert connection is mock_connection

        mock_pool.get_connection.assert_called_once()


def test_transaction_commit():

    connection = MagicMock()

    with patch.object(
        DatabaseConnection,
        "get_connection",
        return_value=connection
    ):

        with DatabaseConnection.transaction() as conn:
            assert conn is connection

    connection.commit.assert_called_once()
    connection.rollback.assert_not_called()
    connection.close.assert_called_once()


def test_transaction_rollback():

    connection = MagicMock()

    with patch.object(
        DatabaseConnection,
        "get_connection",
        return_value=connection
    ):

        with pytest.raises(RuntimeError):

            with DatabaseConnection.transaction():
                raise RuntimeError("Database error")

    connection.commit.assert_not_called()
    connection.rollback.assert_called_once()
    connection.close.assert_called_once()


def test_connection_information():

    connection = MagicMock()

    connection.is_connected.return_value = True
    connection.server_info = "8.4.13"
    connection.database = "system_performance_monitor"

    with patch.object(
        DatabaseConnection,
        "get_connection",
        return_value=connection
    ):

        result = DatabaseConnection.test_connection()

    assert result["connected"] is True
    assert result["server_version"] == "8.4.13"

    assert result["database"] == (
        "system_performance_monitor"
    )


def test_connection_failure():

    with patch.object(
        DatabaseConnection,
        "get_connection",
        side_effect=ConnectionError(
            "MySQL unavailable"
        )
    ):

        with pytest.raises(ConnectionError):

            with DatabaseConnection.transaction():
                pass
