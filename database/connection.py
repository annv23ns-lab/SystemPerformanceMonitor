
import os
from pathlib import Path
from threading import Lock
from contextlib import contextmanager

from dotenv import load_dotenv
from mysql.connector import pooling


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


class DatabaseConnection:
    """Manage MySQL connections using a connection pool."""

    _pool = None
    _lock = Lock()

    @classmethod
    def initialize(cls):
        """Initialize the connection pool once."""

        with cls._lock:
            if cls._pool is not None:
                return

            config = {
                "host": os.getenv("DB_HOST", "127.0.0.1"),
                "port": int(os.getenv("DB_PORT", "3306")),
                "database": os.getenv("DB_NAME"),
                "user": os.getenv("DB_USER"),
                "password": os.getenv("DB_PASSWORD"),
                "charset": "utf8mb4",
                "connection_timeout": 5,
                "autocommit": False,
                "time_zone": "+00:00",
            }

            required_fields = (
                "database",
                "user",
                "password",
            )

            for field in required_fields:
                if not config[field]:
                    raise ValueError(
                        f"Missing database configuration: {field}"
                    )

            cls._pool = pooling.MySQLConnectionPool(
                pool_name="spm_pool",
                pool_size=3,
                pool_reset_session=True,
                **config,
            )

    @classmethod
    def get_connection(cls):
        """Get a connection from the pool."""

        cls.initialize()
        return cls._pool.get_connection()

    @classmethod
    @contextmanager
    def transaction(cls):
        """Provide a managed database transaction."""

        connection = cls.get_connection()

        try:
            yield connection
            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @classmethod
    def test_connection(cls):
        """Check the database connection."""

        with cls.transaction() as connection:
            return {
                "connected": connection.is_connected(),
                "server_version": connection.server_info,
                "database": connection.database,
            }
