"""Read-only Pandas/NumPy analysis of persisted monitoring samples."""
from dataclasses import dataclass
from datetime import timedelta
from numbers import Integral

import numpy as np
import pandas as pd

from services.analytics_service import AnalyticsService, MetricStatistics
from services.trend_service import utc_naive

METRICS = {'cpu': '%', 'ram': '%', 'swap': '%', 'disk': '%',
           'upload': 'B/s', 'download': 'B/s'}
DATASETS = ('cpu', 'memory', 'disk', 'network')


@dataclass(frozen=True)
class Distribution:
    count: int
    q1: float | None
    median: float | None
    q3: float | None
    edges: tuple[float, ...]
    counts: tuple[int, ...]


@dataclass(frozen=True)
class AcademicAnalysis:
    system_id: int
    start: object
    end: object
    bucket_seconds: int
    record_counts: dict[str, int]
    samples: pd.DataFrame
    bucket_means: pd.DataFrame
    bucket_counts: pd.DataFrame
    statistics: dict[str, MetricStatistics]
    distributions: dict[str, Distribution]
    correlation: pd.DataFrame
    pair_counts: pd.DataFrame


class AcademicAnalyticsService:
    MAX_RECORDS = 200_000
    MAX_BUCKETS = 10_080
    MAX_RANGE = timedelta(days=7)

    def __init__(self, historical_repository):
        self.history = historical_repository

    @classmethod
    def _validate(cls, system_id, start, end, bucket_seconds):
        if type(system_id) is not int or not 0 < system_id < 2**64:
            raise ValueError('Invalid system ID')
        start, end = utc_naive(start), utc_naive(end)
        if not timedelta(0) < end - start <= cls.MAX_RANGE:
            raise ValueError('Range must be positive and at most seven days')
        if type(bucket_seconds) is not int or not 1 <= bucket_seconds <= 604800:
            raise ValueError('Invalid bucket interval')
        step = timedelta(seconds=bucket_seconds)
        count, remainder = divmod(end - start, step)
        count += bool(remainder)
        if count > cls.MAX_BUCKETS:
            raise ValueError('Too many buckets; increase bucket_seconds')
        return start, end, count

    def analyze(self, system_id, start, end, *, bucket_seconds=300):
        start, end, _ = self._validate(system_id, start, end, bucket_seconds)
        if not any(row['system_id'] == system_id for row in self.history.get_systems()):
            raise ValueError('System ID not found')
        records = {}; total = 0
        for name in DATASETS:
            rows = getattr(self.history, f'get_{name}_history')(system_id, start, end)
            total += len(rows)
            if total > self.MAX_RECORDS:
                raise ValueError('Record limit exceeded; shorten the time range')
            records[name] = rows
        return self.analyze_records(system_id, start, end, bucket_seconds=bucket_seconds, **records)

    @staticmethod
    def _number(value, upper=None):
        result = AnalyticsService._number(value, 0, upper)
        return np.nan if result is None else result

    @classmethod
    def _frame(cls, records, name, start, end):
        items = []
        for row in records:
            sid = row.get('snapshot_id')
            if isinstance(sid, bool) or not isinstance(sid, Integral) or not 0 < sid < 2**64:
                raise ValueError('Invalid snapshot ID')
            ts = utc_naive(row.get('collected_at'))
            if not start <= ts <= end:
                raise ValueError('Observation outside requested range')
            item = {'snapshot_id': int(sid), 'collected_at': ts}
            if name == 'cpu':
                item['cpu'] = cls._number(row.get('usage_percent'), 100)
            elif name == 'memory':
                item['ram'] = cls._number(row.get('ram_usage_percent'), 100)
                capacity = cls._number(row.get('swap_total'))
                item['swap'] = cls._number(row.get('swap_usage_percent'), 100) if capacity > 0 else np.nan
            elif name == 'network':
                for metric in ('upload', 'download'):
                    item[metric] = cls._number(row.get(metric + '_speed'))
            else:
                mount = row.get('mountpoint')
                if not isinstance(mount, str) or not mount.strip():
                    raise ValueError('Invalid mountpoint')
                capacity = cls._number(row.get('total_bytes'))
                used = cls._number(row.get('used_bytes'))
                item.update(mountpoint=mount, capacity=capacity, used=used,
                            valid=bool(capacity > 0 and 0 <= used <= capacity))
            items.append(item)
        fields = {'cpu': ['cpu'], 'memory': ['ram', 'swap'], 'network': ['upload', 'download'],
                  'disk': ['mountpoint', 'capacity', 'used', 'valid']}[name]
        frame = pd.DataFrame(items, columns=['snapshot_id', 'collected_at', *fields])
        # Keep IDs exact, even above the signed 64-bit range; never cast to float.
        frame['snapshot_id'] = pd.array(frame['snapshot_id'], dtype='UInt64')
        frame['collected_at'] = pd.to_datetime(frame['collected_at'], utc=True)
        if name != 'disk':
            if frame['snapshot_id'].duplicated().any():
                raise ValueError(f'Duplicate {name} snapshot')
            return frame
        if frame.empty:
            return frame[['snapshot_id', 'collected_at']].assign(disk=pd.Series(dtype='float64'))
        group = frame.groupby('snapshot_id', sort=False)
        if (group['collected_at'].nunique() != 1).any():
            raise ValueError('Inconsistent disk timestamps')
        frame['valid'] &= ~frame.duplicated(['snapshot_id', 'mountpoint'], keep=False)
        aggregate = frame.groupby('snapshot_id', sort=False).agg(
            collected_at=('collected_at', 'first'), capacity=('capacity', 'sum'),
            used=('used', 'sum'), valid=('valid', 'all'))
        valid = (aggregate['valid'] & np.isfinite(aggregate['capacity']) &
                 np.isfinite(aggregate['used']) & (aggregate['capacity'] > 0))
        aggregate['disk'] = (100 * (aggregate['used'] / aggregate['capacity'])).where(valid)
        return aggregate.reset_index()[['snapshot_id', 'collected_at', 'disk']]

    @staticmethod
    def _distribution(values):
        data = values.to_numpy(dtype=float)
        data = data[np.isfinite(data)]
        if not len(data):
            return Distribution(0, None, None, None, (), ())
        q = np.quantile(data, [.25, .5, .75], method='linear')
        # Histogram edges are only needed for percentage metrics (0..100).
        # Use explicit fixed bins, avoiding overflow for large byte rates.
        if values.name in ('cpu', 'ram', 'swap', 'disk'):
            counts, edges = np.histogram(data, bins=np.linspace(0, 100, 11))
        else:
            counts, edges = (), ()
        return Distribution(len(data), *map(float, q), tuple(map(float, edges)), tuple(map(int, counts)))

    @classmethod
    def analyze_records(cls, system_id, start, end, *, cpu, memory, disk, network, bucket_seconds=300):
        start, end, count = cls._validate(system_id, start, end, bucket_seconds)
        records = dict(cpu=cpu, memory=memory, disk=disk, network=network)
        counts = {name: len(rows) for name, rows in records.items()}
        if sum(counts.values()) > cls.MAX_RECORDS:
            raise ValueError('Record limit exceeded; shorten the time range')
        frames = [cls._frame(records[name], name, start, end) for name in DATASETS]
        identity = pd.concat([frame[['snapshot_id', 'collected_at']] for frame in frames], ignore_index=True)
        if (identity.groupby('snapshot_id')['collected_at'].nunique() > 1).any():
            raise ValueError('Inconsistent timestamps across metric datasets')
        samples = identity.drop_duplicates('snapshot_id')
        for frame in frames:
            samples = samples.merge(frame.drop(columns='collected_at'), on='snapshot_id', how='left', validate='one_to_one')
        samples = samples.sort_values(['collected_at', 'snapshot_id']).reset_index(drop=True)
        for name in METRICS:
            samples[name] = samples[name].astype('float64')
        values = samples[list(METRICS)]
        stats = {name: AnalyticsService.summarize(values[name], unit, 0, 100 if unit == '%' else None)
                 for name, unit in METRICS.items()}
        distributions = {name: cls._distribution(values[name]) for name in METRICS}
        # Start-anchored half-open buckets, with inclusive final endpoint.
        index = pd.date_range(pd.Timestamp(start, tz='UTC'), periods=count, freq=pd.Timedelta(seconds=bucket_seconds))
        bucket_ids = ((samples['collected_at'] - pd.Timestamp(start, tz='UTC')) // pd.Timedelta(seconds=bucket_seconds)).clip(upper=count - 1)
        grouped = values.groupby(bucket_ids)
        bucket_means = grouped.mean().reindex(range(count)); bucket_means.index = index
        bucket_counts = grouped.count().reindex(range(count), fill_value=0).astype('int64'); bucket_counts.index = index
        # Pairwise complete observations; constant columns have undefined correlation.
        correlation = values.corr(method='pearson', min_periods=2)
        mask = np.isfinite(values.to_numpy(dtype=float)).astype(np.int64)
        pair_counts = pd.DataFrame(mask.T @ mask, index=list(METRICS), columns=list(METRICS))
        # Some Pandas versions return a diagonal of 1 for constant columns.
        for name in METRICS:
            if values[name].nunique(dropna=True) < 2:
                correlation.loc[name, :] = np.nan
                correlation.loc[:, name] = np.nan
        return AcademicAnalysis(system_id, start, end, bucket_seconds, counts, samples, bucket_means,
                                bucket_counts, stats, distributions, correlation, pair_counts)
