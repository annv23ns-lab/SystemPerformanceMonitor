"""Transactional persistence for immutable AlertEvent objects (worker-side I/O).

The caller owns retries and thread scheduling. No automatic transaction replay.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
from math import isfinite
from numbers import Real
import re

from services.alert_service import AlertEvent, EventType, Severity


_FIELDS = (
    'event_key', 'system_id', 'episode_id', 'metric', 'resource_key',
    'event_type', 'severity', 'previous_severity', 'metric_value', 'threshold',
    'created_at', 'observed_span_seconds',
)
_COLUMNS = ', '.join(_FIELDS)
_SELECT = f'SELECT event_id, {_COLUMNS}, acknowledged_at FROM alert_events'
_INSERT = (f'INSERT INTO alert_events ({_COLUMNS}) VALUES '
           f'({", ".join(["%s"] * len(_FIELDS))}) '
           'ON DUPLICATE KEY UPDATE event_id = event_id')


class EventIdentityConflict(ValueError):
    """An existing event key has a different immutable payload."""


def _key(value):
    if not isinstance(value, str) or re.fullmatch(r'[0-9a-f]{32}', value) is None:
        raise ValueError('Expected a lowercase 32-character UUID hex key')
    return value


def _system_id(value):
    if type(value) is not int or not 0 < value < 2**64:
        raise ValueError('Invalid system_id')
    return value


def _utc(value, *, require_aware=False):
    if not isinstance(value, datetime):
        raise ValueError('Expected datetime')
    if value.utcoffset() is None:
        if require_aware:
            raise ValueError('Event timestamp must be timezone-aware')
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _number(value, maximum=None):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError('Invalid numeric value')
    try:
        result = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError('Invalid numeric value') from exc
    if not isfinite(result) or result < 0 or (maximum is not None and result > maximum):
        raise ValueError('Invalid numeric range')
    return result


def _payload(event):
    if not isinstance(event, AlertEvent):
        raise TypeError('Expected AlertEvent')
    metric, resource = event.metric, event.resource_key
    if metric not in ('cpu', 'ram', 'swap', 'disk'):
        raise ValueError('Invalid metric')
    if not isinstance(resource, str) or not resource.strip() or len(resource) > 1024:
        raise ValueError('Invalid resource key')
    if metric != 'disk' and resource != metric:
        raise ValueError('Invalid scalar resource key')
    kind, severity, previous = EventType(event.event_type), Severity(event.severity), Severity(event.previous_severity)
    active = (Severity.WARNING, Severity.CRITICAL)
    if not ((kind == EventType.ACTIVATION and previous == Severity.NORMAL and severity in active)
            or (kind == EventType.SEVERITY_CHANGE and previous in active and severity in active and previous != severity)
            or (kind == EventType.RECOVERY and previous in active and severity == Severity.NORMAL)):
        raise ValueError('Invalid transition')
    return dict(zip(_FIELDS, (
        _key(event.event_key), _system_id(event.system_id), _key(event.episode_id),
        metric, resource, kind.value, severity.value, previous.value,
        _number(event.metric_value, 100), _number(event.threshold, 100),
        _utc(event.created_at, require_aware=True), _number(event.observed_span_seconds),
    )))


class AlertRepository:
    MAX_BATCH = 256
    MAX_RESULTS = 1000

    def __init__(self, transaction=None):
        # Injection allows deterministic tests and rollback-only integration tests.
        self._transaction = transaction or self._default_transaction

    @staticmethod
    def _default_transaction():
        from database.connection import DatabaseConnection
        return DatabaseConnection.transaction()

    @contextmanager
    def _cursor(self):
        with self._transaction() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                yield cursor
            finally:
                cursor.close()

    def get_system_id(self, hostname):
        if not isinstance(hostname, str) or not hostname.strip() or len(hostname) > 255:
            raise ValueError('Invalid hostname')
        with self._cursor() as cursor:
            cursor.execute('SELECT system_id FROM systems WHERE hostname = %s', (hostname,))
            row = cursor.fetchone()
            return None if row is None else row['system_id']

    def register_system(self, system):
        """Reuse the existing system upsert; invoke from a background worker."""
        from database.repository import MonitoringRepository
        with self._cursor() as cursor:
            return MonitoringRepository.save_system(cursor, system)

    def save_event(self, event):
        return self.save_events((event,))[0]

    def save_events(self, events):
        """Atomic bounded batch. Return IDs in input order (including replays).

        Same event key and same payload: existing ID, acknowledgement untouched.
        Same key but different payload: raise and roll back the whole batch.
        """
        payloads = []
        for event in events:
            if len(payloads) >= self.MAX_BATCH:
                raise ValueError('Alert batch exceeds limit')
            payloads.append(_payload(event))
        if not payloads:
            return []
        # Reject conflicting identities before I/O as well.
        unique = {}
        for payload in payloads:
            old = unique.setdefault(payload['event_key'], payload)
            if old != payload:
                raise EventIdentityConflict('Conflicting event payloads in batch')
        ids = {}
        with self._cursor() as cursor:
            # Stable lock order reduces deadlocks with concurrent writers.
            for key, payload in sorted(unique.items()):
                cursor.execute(_INSERT, tuple(payload[f] for f in _FIELDS))
                cursor.execute(_SELECT + ' WHERE event_key = %s FOR UPDATE', (key,))
                row = cursor.fetchone()
                if row is None or any(row[f] != payload[f] for f in _FIELDS):
                    raise EventIdentityConflict('Stored event payload differs from input')
                ids[key] = row['event_id']
        return [ids[p['event_key']] for p in payloads]

    def get_event(self, system_id, event_key):
        params = (_system_id(system_id), _key(event_key))
        with self._cursor() as cursor:
            cursor.execute(_SELECT + ' WHERE system_id = %s AND event_key = %s', params)
            return cursor.fetchone()

    def get_events(self, system_id, start_time, end_time, *, metric=None,
                   severity=None, episode_id=None, limit=200):
        params = [_system_id(system_id), _utc(start_time), _utc(end_time)]
        if params[1] > params[2]:
            raise ValueError('Invalid time range')
        if type(limit) is not int or not 1 <= limit <= self.MAX_RESULTS:
            raise ValueError('Invalid result limit')
        sql = _SELECT + ' WHERE system_id = %s AND created_at BETWEEN %s AND %s'
        if metric is not None:
            if metric not in ('cpu', 'ram', 'swap', 'disk'):
                raise ValueError('Invalid metric filter')
            sql += ' AND metric = %s'
            params.append(metric)
        if severity is not None:
            sql += ' AND severity = %s'
            params.append(Severity(severity).value)
        if episode_id is not None:
            sql += ' AND episode_id = %s'
            params.append(_key(episode_id))
        sql += ' ORDER BY created_at DESC, event_id DESC LIMIT %s'
        params.append(limit)
        with self._cursor() as cursor:
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()

    def acknowledge(self, system_id, event_key):
        """Acknowledge one warning/critical event; never change engine severity.

        Return the row (including the original acknowledgement time on repeats),
        or None if not found for this system. Recovery rows cannot be acknowledged.
        """
        params = (_system_id(system_id), _key(event_key))
        with self._cursor() as cursor:
            cursor.execute(_SELECT + ' WHERE system_id = %s AND event_key = %s FOR UPDATE', params)
            row = cursor.fetchone()
            if row is None:
                return None
            if row['severity'] == 'normal':
                raise ValueError('Recovery event cannot be acknowledged')
            if row['acknowledged_at'] is None:
                cursor.execute('UPDATE alert_events SET acknowledged_at = UTC_TIMESTAMP(6) '
                               'WHERE system_id = %s AND event_key = %s AND acknowledged_at IS NULL', params)
                cursor.execute(_SELECT + ' WHERE system_id = %s AND event_key = %s', params)
                row = cursor.fetchone()
            return row
