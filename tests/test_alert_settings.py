from dataclasses import replace
from datetime import datetime, timezone, timedelta
import json
from unittest.mock import patch
import pytest
from config.alert_settings import (load_alert_settings, save_alert_settings,
                                   validate_rules, settings_path, MAX_BYTES)
from services.alert_service import AlertService, default_rules


def custom_rules():
    rules = default_rules()
    rules['ram'] = replace(rules['ram'], warning=40, critical=99, confirmation_samples=2, hysteresis=3)
    return rules


def test_missing_defaults(tmp_path):
    path = tmp_path / 'missing' / 'settings.json'
    result = load_alert_settings(path)
    assert result.rules == default_rules() and not result.warning
    assert not path.parent.exists()
    with pytest.raises(TypeError):
        result.rules['ram'] = default_rules()['ram']


def test_round_trip(tmp_path):
    path = tmp_path / 'nested' / 'settings.json'
    rules = custom_rules()
    save_alert_settings(rules, path)
    assert load_alert_settings(path).rules == rules
    doc = json.loads(path.read_text())
    assert set(doc) == {'version', 'rules'} and doc['version'] == 1
    assert 'max_gap_seconds' not in doc['rules']['disk']
    assert not list(path.parent.glob('*.tmp'))


@pytest.mark.parametrize('raw', [b'broken', b'[]', b'{"version":2,"rules":{}}',
                                 b'{"version":true,"rules":{}}', b'{"version":1,"version":1,"rules":{}}',
                                 b'\xff', b' ' * (MAX_BYTES + 1)])
def test_invalid_file_falls_back(tmp_path, raw):
    path = tmp_path / 'settings.json'
    path.write_bytes(raw)
    loaded = load_alert_settings(path)
    assert loaded.warning and loaded.rules == default_rules()
    assert path.read_bytes() == raw


@pytest.mark.parametrize('field,value', [('warning', 99), ('critical', 101),
    ('warning', True), ('critical', '99'), ('hysteresis', 0), ('confirmation_samples', 0),
    ('confirmation_samples', 2.5), ('warning', float('nan')), ('extra', 1)])
def test_invalid_metric_rule_falls_back(tmp_path, field, value):
    path = tmp_path / 'settings.json'
    save_alert_settings(custom_rules(), path)
    doc = json.loads(path.read_text())
    doc['rules']['ram'][field] = value
    path.write_text(json.dumps(doc))
    loaded = load_alert_settings(path)
    assert loaded.warning and loaded.rules == default_rules()


def test_missing_metric(tmp_path):
    path = tmp_path / 'settings.json'
    save_alert_settings(custom_rules(), path)
    doc = json.loads(path.read_text())
    del doc['rules']['disk']
    path.write_text(json.dumps(doc))
    assert load_alert_settings(path).warning


def test_reject_unsupported_gap(tmp_path):
    rules = default_rules()
    rules['disk'] = replace(rules['disk'], max_gap_seconds=3)
    path = tmp_path / 'settings.json'
    with pytest.raises(ValueError):
        save_alert_settings(rules, path)
    assert not path.exists()


def test_invalid_save_does_not_replace(tmp_path):
    path = tmp_path / 'settings.json'
    save_alert_settings(default_rules(), path)
    before = path.read_bytes()
    with pytest.raises(ValueError):
        save_alert_settings({}, path)
    assert path.read_bytes() == before


def test_replace_failure_preserves_previous_file(tmp_path):
    path = tmp_path / 'settings.json'
    save_alert_settings(default_rules(), path)
    before = path.read_bytes()
    with patch('config.alert_settings.os.replace', side_effect=PermissionError('locked')):
        with pytest.raises(PermissionError):
            save_alert_settings(custom_rules(), path)
    assert path.read_bytes() == before and not list(tmp_path.glob('*.tmp'))


def test_read_failure_returns_defaults(tmp_path):
    with patch('config.alert_settings.Path.open', side_effect=PermissionError('denied')):
        result = load_alert_settings(tmp_path / 'settings.json')
    assert result.warning and result.rules == default_rules()


def test_saved_rule_drives_new_engine_not_old(tmp_path):
    path = tmp_path / 'settings.json'
    startup = load_alert_settings(path)
    existing = AlertService(1, startup.rules)
    save_alert_settings(custom_rules(), path)
    engine = AlertService(1, load_alert_settings(path).rules)
    base = datetime(2026, 12, 12, tzinfo=timezone.utc)
    def observe(e, t, v):
        return e.evaluate('ram', {'ram': v}, observed_at=base+timedelta(seconds=t), monotonic_time=t)
    assert not observe(existing, 0, 50) and not observe(existing, 1, 50)
    assert not observe(engine, 0, 50)
    event, = observe(engine, 1, 50)
    assert event.severity.value == 'warning' and event.threshold == 40
    assert not observe(engine, 2, 36)
    recovery, = observe(engine, 3, 36)
    assert recovery.event_type.value == 'recovery' and recovery.episode_id == event.episode_id
