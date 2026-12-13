from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest

from services.academic_analytics import AcademicAnalyticsService as Service
from services.analytics_service import AnalyticsService

START = datetime(2026, 12, 11)
END = START + timedelta(minutes=15)


def row(sid, seconds, **kw):
    return dict(snapshot_id=sid, collected_at=START + timedelta(seconds=seconds), **kw)


def analyze(**kw):
    options = dict(cpu=[], memory=[], disk=[], network=[])
    options.update(kw)
    return Service.analyze_records(1, START, END, **options)


def test_empty():
    a = analyze()
    assert a.samples.empty and len(a.bucket_means) == 3
    assert a.bucket_means.isna().all().all()
    assert a.bucket_counts.to_numpy().sum() == 0
    assert a.correlation.isna().all().all()
    assert a.statistics['cpu'].mean is None
    assert a.distributions['cpu'].counts == ()


def test_outer_alignment_by_id():
    a = analyze(cpu=[row(2, 0, usage_percent=0), row(1, 0, usage_percent=30)],
                memory=[row(1, 0, ram_usage_percent=70, swap_total=0, swap_usage_percent=0),
                        row(3, 10, ram_usage_percent=80)])
    assert list(a.samples.snapshot_id) == [1, 2, 3]
    assert a.samples.loc[0, 'ram'] == 70
    assert pd.isna(a.samples.loc[1, 'ram'])
    assert a.statistics['cpu'].sample_count == 2
    assert a.statistics['cpu'].invalid_samples == 1
    assert a.statistics['swap'].sample_count == 0
    assert a.pair_counts.loc['cpu', 'ram'] == 1
    assert np.isnan(a.correlation.loc['cpu', 'ram'])


def test_exact_large_id():
    ids = [1, 2**64 - 1]
    a = analyze(cpu=[row(i, 0, usage_percent=10) for i in ids],
                memory=[row(ids[-1], 0, ram_usage_percent=70)])
    assert list(a.samples.snapshot_id) == ids
    assert a.samples.iloc[-1]['ram'] == 70


@pytest.mark.parametrize('bad', [None, True, '20', float('nan'), float('inf'), -1, 101])
def test_invalid_percentage(bad):
    a = analyze(cpu=[row(1, 0, usage_percent=bad)])
    assert a.statistics['cpu'].invalid_samples == 1
    assert np.isnan(a.samples.loc[0, 'cpu'])


def test_distribution_and_existing_statistics():
    raw = [0, Decimal('10'), 20, 30, 100]
    a = analyze(cpu=[row(i+1, i, usage_percent=v) for i, v in enumerate(raw)])
    assert a.statistics['cpu'] == AnalyticsService.summarize(raw, '%', 0, 100)
    d = a.distributions['cpu']
    assert (d.q1, d.median, d.q3) == (10, 20, 30)
    assert d.edges == tuple(range(0, 101, 10))
    assert sum(d.counts) == d.count == 5
    assert d.counts[-1] == 1


def test_weighted_disk_and_duplicate():
    d = [row(1, 0, mountpoint='C', total_bytes=100, used_bytes=90),
         row(1, 0, mountpoint='D', total_bytes=900, used_bytes=90),
         row(2, 5, mountpoint='C', total_bytes=100, used_bytes=10),
         row(2, 5, mountpoint='C', total_bytes=100, used_bytes=10)]
    a = analyze(disk=d)
    assert a.samples.loc[0, 'disk'] == pytest.approx(18)
    assert np.isnan(a.samples.loc[1, 'disk'])
    assert a.statistics['disk'].invalid_samples == 1


@pytest.mark.parametrize('capacity,used', [(0,0),(10,11),(None,1),(10,-1)])
def test_invalid_disk_group(capacity, used):
    a = analyze(disk=[row(1, 0, mountpoint='C', total_bytes=capacity, used_bytes=used),
                      row(1, 0, mountpoint='D', total_bytes=100, used_bytes=50)])
    assert np.isnan(a.samples.loc[0, 'disk'])


def test_bucket_boundaries_and_gaps():
    a = analyze(cpu=[row(1, 0, usage_percent=10), row(2, 600, usage_percent=20),
                     row(3, 900, usage_percent=40)])
    assert a.bucket_means.cpu.iloc[0] == 10
    assert np.isnan(a.bucket_means.cpu.iloc[1])
    assert a.bucket_means.cpu.iloc[2] == 30
    assert list(a.bucket_counts.cpu) == [1, 0, 2]


def test_correlation_and_constant():
    a = analyze(cpu=[row(i, i, usage_percent=i*10) for i in (1,2,3)],
                memory=[row(i, i, ram_usage_percent=100-i*10, swap_total=10,
                            swap_usage_percent=0) for i in (1,2,3)])
    assert a.correlation.loc['cpu', 'ram'] == pytest.approx(-1)
    assert a.pair_counts.loc['cpu', 'ram'] == 3
    assert np.isnan(a.correlation.loc['swap', 'swap'])
    assert np.isnan(a.correlation.loc['cpu', 'swap'])


def test_network_units_and_zero():
    a = analyze(network=[row(1, 0, upload_speed=0, download_speed=1048576)])
    assert a.statistics['upload'].mean == 0
    assert a.statistics['download'].unit == 'B/s'
    assert a.statistics['download'].mean == 1048576


@pytest.mark.parametrize('records', [
    {'cpu': [row(1,0), row(1,1)]},
    {'cpu': [row(1,0)], 'memory': [row(1,1)]},
    {'disk': [row(1,0,mountpoint='C'), row(1,1,mountpoint='D')]},
    {'cpu': [row(0,0)]}, {'cpu': [row(1,901)]},
    {'disk': [row(1,0,mountpoint='')]},
])
def test_reject_bad_identity(records):
    with pytest.raises(ValueError):
        analyze(**records)


@pytest.mark.parametrize('system_id,start,end,bucket', [(True,START,END,300),(1,END,START,300),
    (1,START,START+timedelta(days=8),300),(1,START,END,0),(1,START,START+timedelta(days=7),1)])
def test_validate_before_query(system_id,start,end,bucket):
    repo=Mock()
    with pytest.raises(ValueError):
        Service(repo).analyze(system_id,start,end,bucket_seconds=bucket)
    assert not repo.mock_calls


def test_repository_read_only_and_utc():
    repo=Mock()
    repo.get_systems.return_value=[{'system_id':1}]
    for name in ('cpu','memory','disk','network'):
        getattr(repo, f'get_{name}_history').return_value=[]
    a=Service(repo).analyze(1,START.replace(tzinfo=timezone.utc),END)
    assert a.start==START and a.samples.empty
    assert [call[0] for call in repo.mock_calls] == ['get_systems','get_cpu_history','get_memory_history','get_disk_history','get_network_history']
    repo.get_cpu_history.assert_called_once_with(1,START,END)


def test_unknown_system():
    repo=Mock(); repo.get_systems.return_value=[]
    with pytest.raises(ValueError, match='not found'):
        Service(repo).analyze(1,START,END)
    repo.get_cpu_history.assert_not_called()


def test_record_limit(monkeypatch):
    monkeypatch.setattr(Service,'MAX_RECORDS',1)
    with pytest.raises(ValueError,match='Record limit'):
        analyze(cpu=[row(1,0),row(2,1)])
    repo=Mock(); repo.get_systems.return_value=[{'system_id':1}]
    repo.get_cpu_history.return_value=[row(1,0),row(2,1)]
    with pytest.raises(ValueError,match='Record limit'):
        Service(repo).analyze(1,START,END)
    repo.get_memory_history.assert_not_called()
