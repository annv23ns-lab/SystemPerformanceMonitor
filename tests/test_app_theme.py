from ui import app as application


def test_theme_load(qapp, monkeypatch, tmp_path):
    theme = tmp_path / 'theme.qss'
    theme.write_text('QWidget { color: red; }', encoding='utf-8')
    monkeypatch.setattr(application, 'THEME_PATH', theme)
    previous = qapp.styleSheet()
    try:
        assert application.load_theme(qapp)
        assert qapp.styleSheet() == 'QWidget { color: red; }'
    finally:
        qapp.setStyleSheet(previous)


def test_missing_theme_falls_back(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(application, 'THEME_PATH', tmp_path / 'missing.qss')
    previous = qapp.styleSheet()
    assert not application.load_theme(qapp)
    assert qapp.styleSheet() == previous
