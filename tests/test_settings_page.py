from unittest.mock import patch
import pytest
from config.alert_settings import load_alert_settings, save_alert_settings
from services.alert_service import default_rules
from ui.pages.settings_page import SettingsPage

pytestmark = pytest.mark.gui

@pytest.fixture
def page(qtbot, tmp_path):
    path = tmp_path / 'alert_settings.json'
    widget = SettingsPage(load_alert_settings(path), path=path)
    qtbot.addWidget(widget)
    widget.show()
    return widget, path


def test_defaults(page):
    widget, path = page
    assert widget._fields['disk'][1].text() == '100.0'
    assert not path.exists()


def test_save_next_restart(page):
    widget, path = page
    widget._fields['ram'][0].setText('40')
    widget.save_button.click()
    assert load_alert_settings(path).rules['ram'].warning == 40
    assert widget._startup['ram'].warning == 85
    assert 'Restart required' in widget.effective_label.text()


def test_invalid_save(page):
    widget, path = page
    widget._fields['cpu'][0].setText('99')
    widget.save_button.click()
    assert 'not saved' in widget.message_label.text() and not path.exists()


def test_restore_defaults_is_draft(page):
    widget, path = page
    widget._fields['ram'][0].setText('40')
    widget.save_button.click()
    widget.reset_button.click()
    assert widget._fields['ram'][0].text() == '85.0'
    assert load_alert_settings(path).rules['ram'].warning == 40
    widget.revert_button.click()
    assert widget._fields['ram'][0].text() == '40.0'
    widget.reset_button.click()
    widget.save_button.click()
    assert load_alert_settings(path).rules == default_rules()
    assert 'Restart required' not in widget.effective_label.text()


def test_write_failure(page):
    widget, path = page
    save_alert_settings(default_rules(), path)
    before = path.read_bytes()
    widget._fields['ram'][0].setText('40')
    with patch('ui.pages.settings_page.save_alert_settings', side_effect=PermissionError('locked')):
        widget.save_button.click()
    assert 'not saved' in widget.message_label.text()
    assert path.read_bytes() == before and widget._saved == default_rules()


def test_loaded_saved_values(qtbot, tmp_path):
    path = tmp_path / 'alert_settings.json'
    rules = default_rules()
    from dataclasses import replace
    rules['cpu'] = replace(rules['cpu'], warning=45.25, confirmation_samples=4)
    save_alert_settings(rules, path)
    widget = SettingsPage(load_alert_settings(path), path=path)
    qtbot.addWidget(widget)
    widget.show()
    assert widget._fields['cpu'][0].text() == '45.25'
    assert widget._fields['cpu'][2].value() == 4
    assert 'CPU: 45.25/95%' in widget.effective_label.text()
