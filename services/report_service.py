"""Read-only, bounded historical report orchestration (no Qt dependencies)."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from services.analytics_service import AnalyticsService, MetricStatistics
from services.trend_service import TrendService, utc_naive


@dataclass(frozen=True, slots=True)
class MetricReport:
    name: str
    statistics: MetricStatistics
    bucket_count: int
    empty_buckets: int
    unavailable_buckets: int
    trend_invalid_samples: int
    first_valid_at: datetime | None
    last_valid_at: datetime | None
    mean_change: float | None
    gap_count: int
    longest_gap_seconds: float | None
    high_load_runs: int
    historical_threshold: float | None


@dataclass(frozen=True, slots=True)
class AlertSummary:
    event_count: int
    truncated: bool
    by_type: tuple[tuple[str, int], ...]
    by_severity: tuple[tuple[str, int], ...]
    acknowledged: int
    acknowledgeable: int
    distinct_episodes: int


@dataclass(frozen=True, slots=True)
class PerformanceReport:
    system_id: int
    start: datetime
    end: datetime
    generated_at: datetime
    bucket_seconds: int
    max_gap_seconds: int
    confirmation_samples: int
    record_counts: tuple[tuple[str, int], ...]
    metrics: tuple[MetricReport, ...]
    alerts: AlertSummary


class ReportService:
    MAX_RECORDS = 200_000  # cumulative, checked after each existing fetchall
    ALERT_LIMIT = 999  # request one extra row to detect truncation
    MAX_SERIES = 64
    DATASETS = ('cpu', 'memory', 'disk', 'network')

    def __init__(self, historical_repository, alert_repository):
        self.history = historical_repository
        self.alerts = alert_repository

    @staticmethod
    def _flatten(values, prefix=''):
        for key, value in values.items():
            name = f'{prefix}.{key}' if prefix else key
            if isinstance(value, MetricStatistics):
                yield name, value
            else:
                yield from ReportService._flatten(value, name)

    @classmethod
    def _alert_summary(cls, rows):
        types = dict.fromkeys(('activation', 'severity_change', 'recovery'), 0)
        severities = dict.fromkeys(('normal', 'warning', 'critical'), 0)
        acknowledged = acknowledgeable = 0
        episodes = set()
        truncated = len(rows) > cls.ALERT_LIMIT
        rows = rows[:cls.ALERT_LIMIT]
        for row in rows:
            types[row['event_type']] += 1
            severities[row['severity']] += 1
            episodes.add(row['episode_id'])
            if row['severity'] in ('warning', 'critical'):
                acknowledgeable += 1
                acknowledged += row['acknowledged_at'] is not None
        return AlertSummary(len(rows), truncated, tuple(types.items()),
                            tuple(severities.items()), acknowledged,
                            acknowledgeable, len(episodes))

    def generate(self, system_id, start, end, *, bucket_seconds=300,
                 max_gap_seconds=15, confirmation_samples=3):
        if type(system_id) is not int or not 0 < system_id < 2**64:
            raise ValueError('Invalid system ID')
        start, end = utc_naive(start), utc_naive(end)
        if not timedelta(0) < end - start <= timedelta(days=7):
            raise ValueError('Report range must be positive and at most seven days')
        options = dict(start=start, end=end, bucket_seconds=bucket_seconds,
                       max_gap_seconds=max_gap_seconds,
                       confirmation_samples=confirmation_samples)
        TrendService.analyze([], **options)  # validate before database I/O
        if not any(row['system_id'] == system_id for row in self.history.get_systems()):
            raise ValueError('System ID not found')
        records = {}
        count = 0
        for name in self.DATASETS:
            rows = getattr(self.history, f'get_{name}_history')(system_id, start, end)
            count += len(rows)
            if count > self.MAX_RECORDS:
                raise ValueError('Report record limit exceeded; shorten time range')
            records[name] = rows
        if len({row['mountpoint'] for row in records['disk']}) + 6 > self.MAX_SERIES:
            raise ValueError('Too many metric series for report')
        stats = dict(self._flatten(AnalyticsService.resource_statistics(**records)))
        trends = TrendService.resource_trends(**records, **options)
        metrics = tuple(MetricReport(
            name, stat, len(trends[name].buckets), trends[name].empty_buckets,
            trends[name].unavailable_buckets, trends[name].invalid_samples,
            trends[name].first_valid_at, trends[name].last_valid_at,
            trends[name].mean_change, len(trends[name].gaps),
            max((gap.seconds for gap in trends[name].gaps), default=None),
            len(trends[name].high_load_runs), trends[name].threshold,
        ) for name, stat in stats.items())
        events = self.alerts.get_events(system_id, start, end, limit=self.ALERT_LIMIT + 1)
        return PerformanceReport(system_id, start, end, datetime.now(timezone.utc).replace(tzinfo=None),
                                 bucket_seconds, max_gap_seconds, confirmation_samples,
                                 tuple((name, len(rows)) for name, rows in records.items()),
                                 metrics, self._alert_summary(events))

    @staticmethod
    def render_text(report):
        def fmt(value):
            return 'N/A' if value is None else f'{value:.4f}'

        def stamp(value):
            return 'N/A' if value is None else value.isoformat(sep=' ') + ' UTC'

        lines = ['SYSTEM PERFORMANCE REPORT', f'System ID: {report.system_id}',
                 f'Range (inclusive): {stamp(report.start)} to {stamp(report.end)}',
                 f'Generated: {stamp(report.generated_at)}',
                 f'Bucket: {report.bucket_seconds}s | Gap threshold: {report.max_gap_seconds}s | Confirmation: {report.confirmation_samples} samples',
                 'Record counts: ' + ', '.join(f'{k}={v}' for k, v in report.record_counts),
                 'Statistics are sample-weighted; P95 nearest rank; population standard deviation.',
                 'Missing buckets are not zeros; coverage is not uptime.',
                 'Historical high-load thresholds are fixed analysis defaults, not current alert settings.',
                 'Partition trend invalid counts include missing partition observations.',
                 'Queries use separate transactions; this is not a single point-in-time database snapshot.',
                 'Alert history includes test events if present; no inference of current active state.', '']
        for metric in report.metrics:
            s = metric.statistics
            name = ''.join(c if c.isprintable() else repr(c)[1:-1] for c in metric.name)
            lines.extend([f'{name} [{s.unit}]',
                          f'  Valid: {s.sample_count} | Invalid/unavailable: {s.invalid_samples}',
                          '  ' + ' | '.join(f'{field}: {fmt(getattr(s, field))}' for field in
                                           ('minimum', 'maximum', 'mean', 'median', 'p95', 'standard_deviation')),
                          f'  Buckets: {metric.bucket_count} | Empty: {metric.empty_buckets} | Without valid data: {metric.unavailable_buckets} | Trend invalid: {metric.trend_invalid_samples}',
                          f'  First/last valid: {stamp(metric.first_valid_at)} / {stamp(metric.last_valid_at)}',
                          f'  First-to-last bucket mean change: {fmt(metric.mean_change)} | Internal gaps: {metric.gap_count} | Longest gap (s): {fmt(metric.longest_gap_seconds)}',
                          f'  Historical high-load runs: {metric.high_load_runs if metric.historical_threshold is not None else "N/A"} | Threshold: {fmt(metric.historical_threshold)}', ''])
        a = report.alerts
        lines.extend(['COMMITTED ALERT SUMMARY',
                      f'Events included: {a.event_count}' + (' (TRUNCATED: newest events only; counts are partial)' if a.truncated else ''),
                      'By type: ' + ', '.join(f'{k}={v}' for k, v in a.by_type),
                      'By severity: ' + ', '.join(f'{k}={v}' for k, v in a.by_severity),
                      f'Acknowledged: {a.acknowledged}/{a.acknowledgeable}',
                      f'Distinct episodes represented: {a.distinct_episodes}',
                      'Disk I/O, collection time and process statistics are not included in this report.',
                      'No database writes requested.'])
        return '\n'.join(lines) + '\n'
