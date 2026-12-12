import os
import logging
from pathlib import Path
from threading import Lock
from contextlib import contextmanager

from dotenv import load_dotenv
from mysql.connector import pooling, errors

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')
logger = logging.getLogger(__name__)


class RetryableConnectionError(ConnectionError):
    """Connection acquisition failed before any transaction work began."""


def is_transient_connection_error(error):
    if isinstance(error, ConnectionError):
        return True
    if not isinstance(error, errors.Error):
        return False
    codes = (1042, 2002, 2003, 2005, 2006, 2013, 2055)
    if getattr(error, 'errno', None) in codes:
        return True
    # Pool reconnect may wrap the original error in InterfaceError.
    return isinstance(error, errors.InterfaceError) and any(
        f'{code} (' in str(error) for code in codes
    )


class DatabaseConnection:
    """Manage MySQL connections using a connection pool."""
    _pool = None
    _lock = Lock()

    @classmethod
    def initialize(cls):
        with cls._lock:
            if cls._pool is not None:
                return
            config = {
                'host': os.getenv('DB_HOST', '127.0.0.1'),
                'port': int(os.getenv('DB_PORT', '3306')),
                'database': os.getenv('DB_NAME'),
                'user': os.getenv('DB_USER'),
                'password': os.getenv('DB_PASSWORD'),
                'charset': 'utf8mb4',
                'connection_timeout': 5,
                'autocommit': False,
                'time_zone': '+00:00',
            }
            for field in ('database', 'user', 'password'):
                if not config[field]:
                    raise ValueError(f'Missing database configuration: {field}')
            cls._pool = pooling.MySQLConnectionPool(
                pool_name='spm_pool', pool_size=3,
                pool_reset_session=True, **config,
            )

    @classmethod
    def get_connection(cls):
        cls.initialize()
        return cls._pool.get_connection()

    @classmethod
    @contextmanager
    def transaction(cls):
        try:
            connection = cls.get_connection()
        except Exception as error:
            if is_transient_connection_error(error):
                raise RetryableConnectionError(str(error)) from error
            raise
        try:
            yield connection
            connection.commit()
        except Exception:
            try:
                connection.rollback()
            except Exception:
                logger.warning('Database rollback failed', exc_info=True)
            raise
        finally:
            try:
                connection.close()
            except Exception:
                # A cleanup failure must not turn a confirmed commit into a retry.
                logger.warning('Database connection cleanup failed', exc_info=True)

    @classmethod
    def test_connection(cls):
        with cls.transaction() as connection:
            return {
                'connected': connection.is_connected(),
                'server_version': connection.server_info,
                'database': connection.database,
            }
