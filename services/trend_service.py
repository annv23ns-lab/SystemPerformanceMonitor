"""Historical, sample-weighted trends. No database or GUI operations."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from itertools import groupby

from services.analytics_service import AnalyticsService, MetricStatistics


@dataclass(frozen=True, slots=True)
class TrendBucket:
    start: datetime
    end: datetime
    statistics: MetricStatistics


@dataclass(frozen=True, slots=True)
class ObservationGap:
    start: datetime
    end: datetime

    @property
    def seconds(self):
        return (self.end - self.start).total_seconds()


@dataclass(frozen=True, slots=True)
class HighLoadRun:
    start: datetime
    end: datetime
    sample_count: int
    peak: float

    @property
    def observed_seconds(self):
        return (self.end - self.start).total_seconds()


@dataclass(frozen=True, slots=True)
class MetricTrend:
    unit: str
    buckets: tuple[TrendBucket, ...]
    gaps: tuple[ObservationGap, ...]
    high_load_runs: tuple[HighLoadRun, ...]
    first_valid_at: datetime | None
    last_valid_at: datetime | None
    threshold: float | None
    mean_change: float | None

    @property
    def sample_count(self):
        return sum(b.statistics.sample_count for b in self.buckets)

    @property
    def invalid_samples(self):
        return sum(b.statistics.invalid_samples for b in self.buckets)

    @property
    def empty_buckets(self):
        return sum(b.statistics.total_samples == 0 for b in self.buckets)

    @property
    def unavailable_buckets(self):
        return sum(b.statistics.sample_count == 0 for b in self.buckets)


def utc_naive(value):
    """Naive datetimes represent UTC, as in the historical repository."""
    if not isinstance(value, datetime):
        raise ValueError("timestamp must be a datetime")
    if value.tzinfo is not None:
        if value.utcoffset() is None:
            raise ValueError("invalid timezone offset")
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


class TrendService:
    MAX_BUCKETS = 10080
    MAX_RANGE = timedelta(days=7)

    @classmethod
    def analyze(cls, observations, *, start, end, unit="", minimum=None,
                maximum=None, bucket_seconds=300, max_gap_seconds=15,
                threshold=None, confirmation_samples=3):
        """Analyze (datetime, value) observations, retaining empty buckets.

        Start-anchored buckets are half-open except the last (inclusive end).
        Duplicate timestamps contribute to descriptive stats but interrupt
        high-load runs; a gap > max_gap_seconds also breaks a run.
        """
        start, end = utc_naive(start), utc_naive(end)
        duration = end - start
        if not timedelta(0) < duration <= cls.MAX_RANGE:
            raise ValueError("time range must be positive and at most seven days")
        for name, value, lower in (("bucket_seconds", bucket_seconds, 1),
                                   ("max_gap_seconds", max_gap_seconds, 1),
                                   ("confirmation_samples", confirmation_samples, 2)):
            if isinstance(value, bool) or not isinstance(value, int) or value < lower:
                raise ValueError(f"{name} must be an integer >= {lower}")
        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValueError("minimum must not exceed maximum")
        # Cap very large intervals at the range itself to avoid timedelta overflow.
        step = timedelta(seconds=min(bucket_seconds, 604800))
        count, remainder = divmod(duration, step)
        count += bool(remainder)
        if count > cls.MAX_BUCKETS:
            raise ValueError("too many buckets; increase bucket_seconds")
        if threshold is not None:
            threshold = AnalyticsService._number(threshold, minimum, maximum)
            if threshold is None:
                raise ValueError("invalid threshold")
        samples = []
        for timestamp, value in observations:
            timestamp = utc_naive(timestamp)
            if not start <= timestamp <= end:
                raise ValueError("observation outside requested range")
            samples.append((timestamp, AnalyticsService._number(value, minimum, maximum)))
        samples.sort(key=lambda item: item[0])
        grouped_values = [[] for _ in range(count)]
        for timestamp, value in samples:
            index = min((timestamp - start) // step, count - 1)
            grouped_values[index].append(value)
        buckets = tuple(TrendBucket(
            start + i * step, start + min(duration, (i + 1) * step),
            AnalyticsService.summarize(values, unit, minimum, maximum),
        ) for i, values in enumerate(grouped_values))
        means = [b.statistics.mean for b in buckets if b.statistics.sample_count]
        change = means[-1] - means[0] if len(means) >= 2 else None
        gaps, runs = [], []
        first_valid = last_valid = None
        run_start = run_end = peak = None
        run_count = 0

        def flush():
            nonlocal run_start, run_end, peak, run_count
            if run_count >= confirmation_samples:
                runs.append(HighLoadRun(run_start, run_end, run_count, peak))
            run_start = run_end = peak = None
            run_count = 0

        for timestamp, group in groupby(samples, key=lambda item: item[0]):
            values = [item[1] for item in group]
            if any(value is not None for value in values):
                if first_valid is None:
                    first_valid = timestamp
                if last_valid is not None and (timestamp - last_valid).total_seconds() > max_gap_seconds:
                    gaps.append(ObservationGap(last_valid, timestamp))
                    flush()
                last_valid = timestamp
            if (threshold is None or len(values) != 1 or values[0] is None
                    or values[0] < threshold):
                flush()
                continue
            value = values[0]
            if run_end is not None and (timestamp - run_end).total_seconds() > max_gap_seconds:
                flush()
            if not run_count:
                run_start, peak = timestamp, value
            run_end = timestamp
            peak = max(peak, value)
            run_count += 1
        flush()
        return MetricTrend(unit, buckets, tuple(gaps), tuple(runs),
                           first_valid, last_valid, threshold, change)

    @classmethod
    def resource_trends(cls, *, cpu, memory, disk, network, start, end,
                        bucket_seconds=300, max_gap_seconds=15, confirmation_samples=3):
        """Adapt the four existing History datasets without querying MySQL."""
        common = dict(start=start, end=end, bucket_seconds=bucket_seconds,
                      max_gap_seconds=max_gap_seconds, confirmation_samples=confirmation_samples)
        def analyze(rows, field, unit="%", threshold=None, swap=False):
            def value(row):
                if swap:
                    capacity = AnalyticsService._number(row.get("swap_total"), 0)
                    if capacity is None or capacity == 0:
                        return None
                return row.get(field)
            return cls.analyze(((row.get("collected_at"), value(row)) for row in rows),
                               unit=unit, minimum=0, maximum=100 if unit == "%" else None,
                               threshold=threshold, **common)
        memory, network = list(memory), list(network)
        groups, partitions = {}, {}
        for row in disk:
            sid, mount = row.get("snapshot_id"), row.get("mountpoint")
            if isinstance(sid, bool) or not isinstance(sid, int) or sid <= 0:
                raise ValueError("disk record requires a positive integer snapshot_id")
            if not isinstance(mount, str) or not mount.strip():
                raise ValueError("disk record requires a nonempty mountpoint")
            timestamp = utc_naive(row.get("collected_at"))
            group = groups.setdefault(sid, (timestamp, {}))
            if group[0] != timestamp:
                raise ValueError("inconsistent timestamps for disk snapshot")
            group[1].setdefault(mount, []).append(row)
        all_mounts = {mount for _, mounts in groups.values() for mount in mounts}
        aggregate = []
        for timestamp, mounts in groups.values():
            for mount in all_mounts - mounts.keys():
                partitions.setdefault(mount, []).append((timestamp, None))
            capacity = occupied = 0.0
            valid = True
            for mount, rows in mounts.items():
                row = rows[0]
                partitions.setdefault(mount, []).append((timestamp, row.get("usage_percent") if len(rows) == 1 else None))
                total = AnalyticsService._number(row.get("total_bytes"), 0)
                used = AnalyticsService._number(row.get("used_bytes"), 0)
                if len(rows) != 1 or total is None or total <= 0 or used is None or used > total:
                    valid = False
                else:
                    capacity += total
                    occupied += used
            aggregate.append((timestamp, 100 * (occupied / capacity) if valid and capacity > 0 else None))
        return {
            "cpu": analyze(cpu, "usage_percent", threshold=85),
            "memory.ram": analyze(memory, "ram_usage_percent", threshold=85),
            "memory.swap": analyze(memory, "swap_usage_percent", threshold=80, swap=True),
            "disk.aggregate": cls.analyze(aggregate, unit="%", minimum=0, maximum=100, **common),
            **{f"disk.partitions.{mount}": cls.analyze(values, unit="%", minimum=0,
                        maximum=100, threshold=90, **common) for mount, values in sorted(partitions.items())},
            **{f"network.{field}": analyze(network, field, "B/s") for field in ("upload_speed", "download_speed")},
        }
