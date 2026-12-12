"""Versioned per-user alert rules, loaded once for each application session."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from types import MappingProxyType
from collections.abc import Mapping

from services.alert_service import AlertRule, default_rules

VERSION = 1
MAX_BYTES = 65536
METRICS = ('cpu', 'ram', 'swap', 'disk')
FIELDS = {'warning', 'critical', 'confirmation_samples', 'hysteresis'}


def settings_path():
    local = os.environ.get('LOCALAPPDATA') if os.name == 'nt' else None
    base = Path(local) / 'SystemPerformanceMonitor' if local else Path.home() / '.spm'
    return base / 'alert_settings.json'


@dataclass(frozen=True)
class LoadedAlertSettings:
    rules: Mapping[str, AlertRule]
    warning: str = ''


def validate_rules(rules):
    defaults = default_rules()
    if not isinstance(rules, Mapping) or set(rules) != set(METRICS):
        raise ValueError('Exactly four metric rules are required')
    for metric in METRICS:
        rule = rules[metric]
        if not isinstance(rule, AlertRule) or rule.max_gap_seconds != defaults[metric].max_gap_seconds:
            raise ValueError(f'{metric}: invalid rule or unsupported sample gap')
    return dict(rules)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def _decode(raw):
    data = json.loads(raw, object_pairs_hook=_unique_object)
    if not isinstance(data, dict) or set(data) != {'version', 'rules'} or type(data['version']) is not int or data['version'] != VERSION:
        raise ValueError('Unsupported alert settings format/version')
    rules = data['rules']
    if not isinstance(rules, dict) or set(rules) != set(METRICS):
        raise ValueError('Exactly four metric rules are required')
    result = {}
    for metric, default in default_rules().items():
        fields = rules[metric]
        if not isinstance(fields, dict) or set(fields) != FIELDS:
            raise ValueError(f'{metric}: unexpected or missing fields')
        result[metric] = AlertRule(**fields, max_gap_seconds=default.max_gap_seconds)
    return result


def load_alert_settings(path=None):
    path = Path(path) if path is not None else settings_path()
    try:
        with path.open('rb') as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError('Settings file too large')
        return LoadedAlertSettings(MappingProxyType(_decode(raw)))
    except FileNotFoundError:
        return LoadedAlertSettings(MappingProxyType(default_rules()))
    except (OSError, ValueError, TypeError, OverflowError, RecursionError) as error:
        return LoadedAlertSettings(MappingProxyType(default_rules()),
                                   f'Could not load saved settings ({type(error).__name__}). Defaults are active; file was not changed.')


def save_alert_settings(rules, path=None):
    rules = validate_rules(rules)
    path = Path(path) if path is not None else settings_path()
    data = {'version': VERSION, 'rules': {m: {name: getattr(rules[m], name) for name in sorted(FIELDS)} for m in METRICS}}
    raw = json.dumps(data, indent=2, allow_nan=False).encode('utf-8') + b'\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix='.alert-settings-', suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
