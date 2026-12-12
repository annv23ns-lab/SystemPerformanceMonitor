from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from services.analytics_service import AnalyticsService
from services.trend_service import TrendService

START = datetime(2026, 12, 11)
END = START + timedelta(seconds=30)


def t(seconds):
    return START + timedelta(seconds=seconds)


def analyze(values, **kwargs):
    options = dict(start=START, end=END, bucket_seconds=10, max_gap_seconds=6,
                   unit='%', minimum=0, maximum=100, threshold=85)
    options.update(kwargs)
    return TrendService.analyze(((t(s), v) for s, v in values), **options)


def test_bucket_edges_and_inclusive_end():
    result = analyze([(30, 30), (10, 10), (0, 0), (20, 20), (9, 9)])
    assert [b.statistics.sample_count for b in result.buckets] == [2, 1, 2]
    assert [b.statistics.mean for b in result.buckets] == [4.5, 10, 25]
    assert result.mean_change == 20.5
    assert result.first_valid_at == START and result.last_valid_at == END
    assert result.buckets[-1].end == END


def test_partial_final_bucket():
    result = analyze([(25, 90)], end=t(25))
    assert len(result.buckets) == 3
    assert result.buckets[-1].end == t(25)
    assert result.buckets[-1].statistics.mean == 90


def test_empty_and_invalid_buckets():
    result = analyze([(0, None), (21, 10), (23, float('nan'))])
    assert result.sample_count == 1 and result.invalid_samples == 2
    assert result.empty_buckets == 1 and result.unavailable_buckets == 2
    assert result.buckets[0].statistics.mean is None
    assert result.mean_change is None
    assert result.gaps == ()


def test_no_data():
    result = analyze([])
    assert result.empty_buckets == result.unavailable_buckets == 3
    assert result.first_valid_at is result.last_valid_at is None
    assert result.mean_change is None and not result.high_load_runs


def test_nearest_rank_and_population_stddev():
    result = analyze([(0, 10), (1, 20), (2, 30)])
    assert result.buckets[0].statistics == AnalyticsService.summarize([10, 20, 30], '%', 0, 100)


def test_utc_normalization():
    local = timezone(timedelta(hours=7))
    timestamp = START.replace(tzinfo=timezone.utc).astimezone(local)
    result = TrendService.analyze([(timestamp, Decimal('42'))], start=timestamp, end=END, bucket_seconds=10)
    assert result.first_valid_at == START
    assert result.buckets[0].statistics.mean == 42


def test_gap_exact_boundary():
    result = analyze([(0, 85), (6, 86), (12, 88), (19, 90), (25, 91), (30, 92)])
    assert [g.seconds for g in result.gaps] == [7]
    assert [r.sample_count for r in result.high_load_runs] == [3, 3]
    assert result.high_load_runs[0].observed_seconds == 12
    assert result.high_load_runs[1].peak == 92


@pytest.mark.parametrize('breaker', [84.9, None, float('nan'), True, 101, -1, '90'])
def test_breaker_terminates_run(breaker):
    result = analyze([(0, 90), (2, 90), (4, breaker), (6, 90), (8, 90)])
    assert not result.high_load_runs


def test_duplicate_timestamps_break_run_but_count_in_stats():
    result = analyze([(0, 90), (2, 90), (2, 95), (4, 90), (6, 90)])
    assert result.sample_count == 5
    assert not result.high_load_runs


def test_duplicate_invalid_also_breaks_run():
    result = analyze([(0, 90), (2, None), (2, 90), (4, 90), (6, 90)])
    assert result.sample_count == 4 and result.invalid_samples == 1
    assert not result.high_load_runs


def test_invalid_samples_do_not_hide_gaps():
    result = analyze([(0, 90), (5, None), (10, 90)])
    assert result.gaps[0].seconds == 10


def test_threshold_disabled():
    result = analyze([(0, 90), (2, 90), (4, 90)], threshold=None)
    assert not result.high_load_runs


def test_run_crosses_bucket_boundary():
    result = analyze([(8, 85), (10, 86), (12, 87), (14, 84)])
    run, = result.high_load_runs
    assert (run.start, run.end, run.sample_count, run.peak) == (t(8), t(12), 3, 87)


@pytest.mark.parametrize('options', [
    {'start': END}, {'end': START + timedelta(days=8)},
    {'bucket_seconds': 0}, {'bucket_seconds': True}, {'max_gap_seconds': 0},
    {'confirmation_samples': 1}, {'threshold': 101}, {'threshold': float('nan')},
    {'minimum': 101}, {'end': START + timedelta(days=7), 'bucket_seconds': 1},
])
def test_invalid_options(options):
    with pytest.raises(ValueError):
        analyze([], **options)


@pytest.mark.parametrize('seconds', [-1, 31])
def test_outside_range(seconds):
    with pytest.raises(ValueError, match='outside'):
        analyze([(seconds, 50)])


def test_bad_timestamp():
    with pytest.raises(ValueError, match='datetime'):
        TrendService.analyze([('not datetime', 20)], start=START, end=END)


def disk_row(sid, mount, total, used, timestamp=START):
    return dict(snapshot_id=sid, mountpoint=mount, total_bytes=total, used_bytes=used,
                collected_at=timestamp, usage_percent=100 * used / total if total else None)


def resources(**kwargs):
    options = dict(cpu=[], memory=[], disk=[], network=[], start=START, end=END,
                   bucket_seconds=10, max_gap_seconds=6)
    options.update(kwargs)
    return TrendService.resource_trends(**options)


def test_disk_weighted_and_snapshot_count():
    result = resources(disk=[disk_row(1, 'C:', 100, 90), disk_row(1, 'D:', 900, 90),
                             disk_row(2, 'C:', 100, 80, t(5)), disk_row(2, 'D:', 900, 100, t(5))])
    assert result['disk.aggregate'].sample_count == 2
    assert result['disk.aggregate'].buckets[0].statistics.mean == pytest.approx(18)
    assert result['disk.partitions.C:'].buckets[0].statistics.mean == 85
    assert result['disk.aggregate'].threshold is None


def test_disk_duplicate_and_invalid_capacity():
    result = resources(disk=[disk_row(1, 'C:', 100, 90), disk_row(1, 'C:', 100, 80),
                             disk_row(1, 'D:', 900, 90), disk_row(2, 'C:', 0, 0, t(5))])
    assert result['disk.aggregate'].invalid_samples == 2
    assert result['disk.partitions.C:'].invalid_samples == 2
    assert result['disk.partitions.D:'].sample_count == 1


def test_disk_inconsistent_timestamp():
    with pytest.raises(ValueError, match='inconsistent'):
        resources(disk=[disk_row(1, 'C:', 100, 90), disk_row(1, 'D:', 900, 90, t(5))])


@pytest.mark.parametrize('field,value', [('snapshot_id', True), ('snapshot_id', 0), ('mountpoint', '')])
def test_invalid_disk_identity(field, value):
    row = disk_row(1, 'C:', 100, 90)
    row[field] = value
    with pytest.raises(ValueError):
        resources(disk=[row])


def test_resource_adapter_units_and_unavailable_swap():
    result = resources(cpu=[{'collected_at': START, 'usage_percent': 0}],
                       memory=[{'collected_at': START, 'ram_usage_percent': 85, 'swap_total': 0, 'swap_usage_percent': 0}],
                       network=[{'collected_at': START, 'upload_speed': 500, 'download_speed': -1}])
    assert result['cpu'].sample_count == 1
    assert result['memory.ram'].threshold == 85
    assert result['memory.swap'].invalid_samples == 1
    assert result['network.upload_speed'].unit == 'B/s'
    assert result['network.upload_speed'].buckets[0].statistics.mean == 500
    assert result['network.download_speed'].invalid_samples == 1


def test_consistency_with_statistics_and_no_mutation():
    rows = [dict(collected_at=t(i), usage_percent=v) for i, v in enumerate([0, 20, None, 100])]
    before = [dict(row) for row in rows]
    result = resources(cpu=iter(rows))['cpu']
    assert result.buckets[0].statistics == AnalyticsService.cpu_statistics(rows)
    assert rows == before


def test_missing_partition_breaks_run():
    result = resources(disk=[disk_row(i+1, 'D:', 100, 10, t(i*2)) for i in range(5)] +
                            [disk_row(i+1, 'C:', 100, 95, t(i*2)) for i in (0, 1, 3, 4)])
    trend = result['disk.partitions.C:']
    assert trend.sample_count == 4 and trend.invalid_samples == 1
    assert not trend.high_load_runs
