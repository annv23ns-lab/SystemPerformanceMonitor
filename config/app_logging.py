"""Application-owned logging; no database configuration or raw exception text."""
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys

LOGGER = logging.getLogger('spm')
LOGGER.addHandler(logging.NullHandler())
LOGGER.propagate = False
MAX_BYTES = 2 * 1024 * 1024
BACKUP_COUNT = 3


def log_path():
    local = os.environ.get('LOCALAPPDATA') if os.name == 'nt' else None
    base = Path(local) / 'SystemPerformanceMonitor' if local else Path.home() / '.spm'
    return base / 'logs' / 'spm.log'


def close_app_logging():
    """Close only handlers owned by this module, not root or third-party handlers."""
    for handler in tuple(LOGGER.handlers):
        if getattr(handler, '_spm_owned', False):
            LOGGER.removeHandler(handler)
            handler.close()


def configure_app_logging(path=None):
    """Return log path, or None if file logging cannot be opened; keep console if available."""
    close_app_logging()
    LOGGER.setLevel(logging.INFO)
    if sys.stdout is not None:
        console = logging.StreamHandler(sys.stdout)
        console._spm_owned = True
        console.setFormatter(logging.Formatter('%(message)s'))
        LOGGER.addHandler(console)
    try:
        path = Path(path) if path is not None else log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT,
                                      encoding='utf-8')
    except OSError:
        LOGGER.warning('File logging unavailable; check log directory permissions.')
        return None
    handler._spm_owned = True
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s | %(message)s'))
    LOGGER.addHandler(handler)
    return path


def log_counters(title, stats, fields):
    """Log allowlisted scalar counters, never arbitrary strings or error details."""
    LOGGER.info('%s', title)
    for label, key in fields:
        value = stats.get(key)
        if value is None or type(value) in (int, float, bool):
            LOGGER.info('%s: %s', label, value)
