from pathlib import Path
import sys

from config import runtime_paths as paths


def test_source_paths(monkeypatch, tmp_path):
    monkeypatch.delattr(sys, 'frozen', raising=False)
    monkeypatch.chdir(tmp_path)
    root = Path(paths.__file__).resolve().parent.parent
    assert paths.application_dir() == root
    assert paths.env_path() == root / '.env'
    assert paths.theme_path() == root / 'ui' / 'themes' / 'dark.qss'
    assert paths.theme_path().is_file()


def test_frozen_paths(monkeypatch, tmp_path):
    app = tmp_path / 'dist' / 'SPM'
    internal = app / '_internal'
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, 'executable', str(app / 'SystemPerformanceMonitor.exe'))
    monkeypatch.setattr(paths, '__file__', str(internal / 'config' / 'runtime_paths.py'))
    monkeypatch.chdir(tmp_path)
    assert paths.env_path() == app / '.env'
    assert paths.theme_path() == internal / 'ui' / 'themes' / 'dark.qss'


def test_explicit_env_and_precedence(monkeypatch, tmp_path):
    app = tmp_path / 'app'
    app.mkdir()
    (app / '.env').write_text('SPM_TEST_A=from_file\nSPM_TEST_B=from_file\n', encoding='utf-8')
    monkeypatch.setattr(paths, 'application_dir', lambda: app)
    monkeypatch.setenv('SPM_TEST_A', 'external')
    monkeypatch.delenv('SPM_TEST_B', raising=False)
    assert paths.load_database_environment()
    import os
    try:
        assert os.environ['SPM_TEST_A'] == 'external'
        assert os.environ['SPM_TEST_B'] == 'from_file'
    finally:
        os.environ.pop('SPM_TEST_B', None)


def test_missing_env_no_cwd_fallback(monkeypatch, tmp_path):
    app = tmp_path / 'app'
    app.mkdir()
    (tmp_path / '.env').write_text('SPM_TEST_C=wrong_file\n', encoding='utf-8')
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(paths, 'application_dir', lambda: app)
    monkeypatch.delenv('SPM_TEST_C', raising=False)
    import os
    assert not paths.load_database_environment()
    assert 'SPM_TEST_C' not in os.environ
