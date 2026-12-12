"""Pure statistics on historical monitoring records; no SQL or Qt dependencies."""

from dataclasses import dataclass
from decimal import Decimal
from math import ceil, isfinite
from numbers import Real
from statistics import mean, median, pstdev


@dataclass(frozen=True, slots=True)
class MetricStatistics:
    unit: str
    sample_count: int
    invalid_samples: int
    minimum: float | None
    maximum: float | None
    mean: float | None
    median: float | None
    p95: float | None
    standard_deviation: float | None

    @property
    def total_samples(self):
        return self.sample_count + self.invalid_samples


class AnalyticsService:
    """Calculate sample-weighted (not time-weighted) descriptive statistics."""

    @staticmethod
    def _number(value, minimum=None, maximum=None):
        if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
            return None
        try:
            number = float(value)
        except (ValueError, OverflowError, TypeError):
            return None
        if not isfinite(number):
            return None
        if minimum is not None and number < minimum:
            return None
        if maximum is not None and number > maximum:
            return None
        return number

    @classmethod
    def summarize(cls, values, unit="", minimum=None, maximum=None):
        """P95 uses nearest rank; standard deviation is population-based."""
        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValueError("minimum must not exceed maximum")
        valid = []
        invalid = 0
        for value in values:
            number = cls._number(value, minimum, maximum)
            if number is None:
                invalid += 1
            else:
                valid.append(number)
        valid.sort()
        count = len(valid)
        if not count:
            return MetricStatistics(unit, 0, invalid, None, None, None, None, None, None)
        return MetricStatistics(
            unit, count, invalid, valid[0], valid[-1], mean(valid),
            median(valid), valid[ceil(0.95 * count) - 1], pstdev(valid),
        )

    @classmethod
    def cpu_statistics(cls, records):
        return cls.summarize((row.get("usage_percent") for row in records), "%", 0, 100)

    @classmethod
    def memory_statistics(cls, records):
        rows = list(records)
        def swap_value(row):
            capacity = cls._number(row.get("swap_total"), 0)
            return row.get("swap_usage_percent") if capacity is not None and capacity > 0 else None
        return {
            "ram": cls.summarize((row.get("ram_usage_percent") for row in rows), "%", 0, 100),
            "swap": cls.summarize((swap_value(row) for row in rows), "%", 0, 100),
        }

    @classmethod
    def disk_statistics(cls, records):
        """One aggregate observation per snapshot; one series per mountpoint.

        Reject invalid capacity or duplicate mountpoints for an entire aggregate
        snapshot instead of computing a misleading partial total. A mountpoint
        series uses its stored usage percentage. Absent rows cannot be inferred.
        """
        snapshots = {}
        partitions = {}
        for row in records:
            snapshot_id = row.get("snapshot_id")
            mountpoint = row.get("mountpoint")
            if isinstance(snapshot_id, bool) or not isinstance(snapshot_id, int) or snapshot_id <= 0:
                raise ValueError("disk record requires a positive integer snapshot_id")
            if not isinstance(mountpoint, str) or not mountpoint.strip():
                raise ValueError("disk record requires a nonempty mountpoint")
            snapshots.setdefault(snapshot_id, {}).setdefault(mountpoint, []).append(row)
        aggregate_values = []
        for group in snapshots.values():
            total = used = 0.0
            valid_group = True
            for mountpoint, rows in group.items():
                if len(rows) != 1:
                    partitions.setdefault(mountpoint, []).append(None)
                    valid_group = False
                    continue
                row = rows[0]
                partitions.setdefault(mountpoint, []).append(row.get("usage_percent"))
                capacity = cls._number(row.get("total_bytes"), 0)
                occupied = cls._number(row.get("used_bytes"), 0)
                if capacity is None or capacity <= 0 or occupied is None or occupied > capacity:
                    valid_group = False
                    continue
                total += capacity
                used += occupied
            aggregate_values.append(100 * (used / total) if valid_group and total > 0 else None)
        return {
            "aggregate": cls.summarize(aggregate_values, "%", 0, 100),
            "partitions": {key: cls.summarize(values, "%", 0, 100)
                           for key, values in sorted(partitions.items())},
        }

    @classmethod
    def network_statistics(cls, records):
        rows = list(records)
        return {key: cls.summarize((row.get(key) for row in rows), "B/s", 0)
                for key in ("upload_speed", "download_speed")}

    @classmethod
    def disk_io_statistics(cls, records):
        rows = list(records)
        return {key: cls.summarize((row.get(key) for row in rows), "B/s", 0)
                for key in ("read_speed", "write_speed")}

    @classmethod
    def collection_statistics(cls, records):
        return cls.summarize((row.get("collection_time_ms") for row in records), "ms", 0)

    @classmethod
    def resource_statistics(cls, *, cpu, memory, disk, network):
        """Match the four existing History repository datasets exactly."""
        return {
            "cpu": cls.cpu_statistics(cpu),
            "memory": cls.memory_statistics(memory),
            "disk": cls.disk_statistics(disk),
            "network": cls.network_statistics(network),
        }
