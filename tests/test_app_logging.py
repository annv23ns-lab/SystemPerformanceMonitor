import logging
import sys
import pytest
from config import app_logging as logs


@pytest.fixture(autouse=True)
def cleanup():
    yield
    logs.close_app_logging()


def test_file_and_console(tmp_path, capsys):
    path = tmp_path / 'logs' / 'spm.log'
    assert logs.configure_app_logging(path) == path
    logs.LOGGER.info('startup')
    assert 'startup' in path.read_text(encoding='utf-8')
    assert 'startup' in capsys.readouterr().out


def test_no_console(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'stdout', None)
    path = tmp_path / 'spm.log'
    assert logs.configure_app_logging(path) == path
    logs.LOGGER.info('shutdown')
    assert 'shutdown' in path.read_text(encoding='utf-8')


def test_reconfigure_no_duplicates(tmp_path):
    path = tmp_path / 'spm.log'
    logs.configure_app_logging(path)
    logs.configure_app_logging(path)
    logs.LOGGER.info('unique-marker')
    assert path.read_text(encoding='utf-8').count('unique-marker') == 1


def test_rotation(tmp_path, monkeypatch):
    monkeypatch.setattr(logs, 'MAX_BYTES', 256)
    monkeypatch.setattr(logs, 'BACKUP_COUNT', 2)
    path = tmp_path / 'spm.log'
    logs.configure_app_logging(path)
    for _ in range(30):
        logs.LOGGER.info('x' * 100)
    assert path.exists() and (tmp_path / 'spm.log.1').exists()
    assert len(list(tmp_path.glob('spm.log*'))) == 3


def test_file_unavailable(tmp_path, capsys):
    blocked = tmp_path / 'blocked'
    blocked.write_text('not a directory')
    assert logs.configure_app_logging(blocked / 'spm.log') is None
    assert 'File logging unavailable' in capsys.readouterr().out


def test_allowlist_excludes_raw_errors(tmp_path):
    path = tmp_path / 'spm.log'
    logs.configure_app_logging(path)
    logs.log_counters('summary', {'count': 42, 'last_error': 'secret-example',
                                  'invalid': 'secret-example'},
                      [('Count', 'count'), ('Invalid', 'invalid')])
    text = path.read_text(encoding='utf-8')
    assert 'Count: 42' in text and 'secret-example' not in text


def test_close_keeps_external_handler(tmp_path):
    handler = logging.NullHandler()
    logs.LOGGER.addHandler(handler)
    try:
        logs.configure_app_logging(tmp_path / 'spm.log')
        logs.close_app_logging()
        assert handler in logs.LOGGER.handlers
        assert not any(getattr(h, '_spm_owned', False) for h in logs.LOGGER.handlers)
    finally:
        logs.LOGGER.removeHandler(handler)
