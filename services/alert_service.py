"""Bounded, single-owner threshold alert state machine; no I/O."""
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from math import isfinite
from numbers import Real
from decimal import Decimal
from collections.abc import Mapping
from uuid import uuid4


class Severity(StrEnum):
    NORMAL = "normal"
    WARNING = "warning"
    CRITICAL = "critical"


class EventType(StrEnum):
    ACTIVATION = "activation"
    SEVERITY_CHANGE = "severity_change"
    RECOVERY = "recovery"


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
        return None
    try:
        result = float(value)
    except (OverflowError, ValueError):
        return None
    return result if isfinite(result) else None


@dataclass(frozen=True, slots=True)
class AlertRule:
    warning: float
    critical: float
    confirmation_samples: int = 3
    hysteresis: float = 5.0
    max_gap_seconds: float = 3.0

    def __post_init__(self):
        w, c, h, g = map(_number, (self.warning, self.critical,
                                  self.hysteresis, self.max_gap_seconds))
        if None in (w, c, h, g) or not (0 < w < c <= 100 and 0 < h < w and g > 0):
            raise ValueError("Invalid alert thresholds, hysteresis or gap")
        if type(self.confirmation_samples) is not int or not 1 <= self.confirmation_samples <= 100:
            raise ValueError("confirmation_samples must be an integer in [1, 100]")
        for name, value in zip(("warning", "critical", "hysteresis", "max_gap_seconds"), (w, c, h, g)):
            object.__setattr__(self, name, value)


def default_rules():
    return {"cpu": AlertRule(85, 95), "ram": AlertRule(85, 95),
            "swap": AlertRule(80, 90), "disk": AlertRule(90, 100, max_gap_seconds=30)}


@dataclass(frozen=True, slots=True)
class AlertEvent:
    event_key: str
    episode_id: str
    system_id: int
    metric: str
    resource_key: str
    event_type: EventType
    severity: Severity
    previous_severity: Severity
    metric_value: float
    threshold: float
    created_at: datetime
    observed_span_seconds: float


@dataclass(frozen=True, slots=True)
class ActiveAlert:
    episode_id: str
    system_id: int
    metric: str
    resource_key: str
    severity: Severity
    activated_at: datetime
    last_valid_at: datetime
    last_value: float
    data_available: bool


@dataclass(frozen=True, slots=True)
class EvaluationCounters:
    accepted_frames: int
    ignored_frames: int
    invalid_observations: int
    missing_observations: int
    rejected_resources: int
    gap_resets: int
    emitted_events: int


@dataclass(slots=True)
class _State:
    severity: Severity = Severity.NORMAL
    episode_id: str = ""
    activated_at: datetime | None = None
    activated_mono: float = 0.0
    last_valid_at: datetime | None = None
    last_value: float = 0.0
    available: bool = False
    warning_count: int = 0
    critical_count: int = 0
    recovery_count: int = 0
    downgrade_count: int = 0

    def reset_streaks(self):
        self.warning_count = self.critical_count = self.recovery_count = self.downgrade_count = 0


class AlertService:
    """One engine per system. Call from one worker, using source capture monotonic time.

    Each evaluate call is a complete fresh frame for a single metric. CPU/RAM/swap
    use their metric name as key; disk uses mountpoints. A missing key in a fresh
    frame is missing evidence. Repeated/out-of-order source timestamps are ignored.
    Returned events must be consumed by the caller; no queue or DB I/O here.
    """
    def __init__(self, system_id: int, rules: Mapping[str, AlertRule] | None = None,
                 *, max_disk_resources: int = 128):
        if type(system_id) is not int or system_id <= 0:
            raise ValueError("system_id must be a positive integer")
        if type(max_disk_resources) is not int or not 1 <= max_disk_resources <= 4096:
            raise ValueError("max_disk_resources must be in [1, 4096]")
        self.system_id = system_id
        self._rules = default_rules() if rules is None else dict(rules)
        if set(self._rules) != {"cpu", "ram", "swap", "disk"} or not all(isinstance(r, AlertRule) for r in self._rules.values()):
            raise ValueError("Supply one AlertRule for each supported metric")
        self._max_disk = max_disk_resources
        self._states: dict[tuple[str, str], _State] = {}
        self._last_frame: dict[str, float] = {}
        self._accepted = self._ignored = self._invalid = self._missing = self._rejected = self._gaps = self._events = 0

    @property
    def counters(self):
        return EvaluationCounters(self._accepted, self._ignored, self._invalid,
                                  self._missing, self._rejected, self._gaps, self._events)

    @property
    def tracked_resources(self):
        return len(self._states)

    def active_alerts(self):
        return tuple(ActiveAlert(s.episode_id, self.system_id, metric, key, s.severity,
                                 s.activated_at, s.last_valid_at, s.last_value, s.available)
                     for (metric, key), s in sorted(self._states.items())
                     if s.severity != Severity.NORMAL)

    def evaluate(self, metric: str, observations: Mapping[str, object], *,
                 observed_at: datetime, monotonic_time: float) -> tuple[AlertEvent, ...]:
        if metric not in self._rules or not isinstance(observations, Mapping):
            raise ValueError("Unknown metric or invalid observations mapping")
        if not isinstance(observed_at, datetime) or observed_at.utcoffset() is None:
            raise ValueError("observed_at must be a timezone-aware datetime")
        timestamp = observed_at.astimezone(timezone.utc)
        mono = _number(monotonic_time)
        if mono is None or mono < 0:
            raise ValueError("monotonic_time must be finite and nonnegative")
        if any(not isinstance(k, str) or not k.strip() or len(k) > 1024 for k in observations):
            raise ValueError("Invalid resource key")
        if metric != "disk" and set(observations) - {metric}:
            raise ValueError("Scalar metric must use its metric name as key")
        prev = self._last_frame.get(metric)
        if prev is not None and mono <= prev:
            self._ignored += 1
            return ()
        rule = self._rules[metric]
        self._last_frame[metric] = mono
        self._accepted += 1
        gap = prev is not None and mono - prev > rule.max_gap_seconds
        if gap:
            self._gaps += 1
        if metric != "disk" and not observations and (metric, metric) not in self._states:
            self._missing += 1
        for identity, state in tuple(self._states.items()):
            if identity[0] != metric:
                continue
            if gap:
                state.reset_streaks()
            if identity[1] not in observations:
                self._missing += 1
                state.reset_streaks()
                state.available = False
                if state.severity == Severity.NORMAL:
                    del self._states[identity]
        output = []
        disk_count = sum(m == "disk" for m, _ in self._states)
        for key, raw in sorted(observations.items()):
            identity = (metric, key)
            state = self._states.get(identity)
            value = _number(raw)
            if value is None or not 0 <= value <= 100:
                self._invalid += 1
                if state is not None:
                    state.reset_streaks()
                    state.available = False
                continue
            if state is None:
                if metric == "disk" and disk_count >= self._max_disk:
                    self._rejected += 1
                    continue
                state = self._states[identity] = _State()
                if metric == "disk":
                    disk_count += 1
            state.available, state.last_valid_at, state.last_value = True, timestamp, value
            event = self._advance(metric, key, state, rule, value, timestamp, mono)
            if event is not None:
                output.append(event)
        self._events += len(output)
        return tuple(output)

    def _advance(self, metric, key, s, r, value, timestamp, mono):
        old = s.severity
        n = r.confirmation_samples
        # Independent confirmation streaks permit direct critical and direct recovery.
        s.warning_count = min(n, s.warning_count + 1) if value >= r.warning else 0
        s.critical_count = min(n, s.critical_count + 1) if value >= r.critical else 0
        s.recovery_count = min(n, s.recovery_count + 1) if value < r.warning - r.hysteresis else 0
        s.downgrade_count = min(n, s.downgrade_count + 1) if value < r.critical - r.hysteresis else 0
        target, threshold = old, r.warning
        if old == Severity.NORMAL:
            if s.critical_count >= n:
                target, threshold = Severity.CRITICAL, r.critical
            elif s.warning_count >= n:
                target = Severity.WARNING
        elif old == Severity.WARNING:
            if s.critical_count >= n:
                target, threshold = Severity.CRITICAL, r.critical
            elif s.recovery_count >= n:
                target, threshold = Severity.NORMAL, r.warning - r.hysteresis
        else:
            if s.recovery_count >= n:
                target, threshold = Severity.NORMAL, r.warning - r.hysteresis
            elif s.downgrade_count >= n:
                target, threshold = Severity.WARNING, r.critical - r.hysteresis
        if target == old:
            return None
        if old == Severity.NORMAL:
            event_type = EventType.ACTIVATION
            s.episode_id, s.activated_at, s.activated_mono = uuid4().hex, timestamp, mono
        elif target == Severity.NORMAL:
            event_type = EventType.RECOVERY
        else:
            event_type = EventType.SEVERITY_CHANGE
        event = AlertEvent(uuid4().hex, s.episode_id, self.system_id, metric, key,
                           event_type, target, old, value, threshold, timestamp,
                           mono - s.activated_mono)
        s.severity = target
        if target == Severity.NORMAL:
            s.reset_streaks()
            s.episode_id, s.activated_at = "", None
        return event
