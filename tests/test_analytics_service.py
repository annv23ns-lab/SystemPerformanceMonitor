from decimal import Decimal
import math

import pytest

from services.analytics_service import AnalyticsService as A


def test_basic_statistics():
    s = A.summarize([20, 35, 45, 60, 90], "%", 0, 100)
    assert (s.minimum, s.maximum, s.mean, s.median, s.p95) == (20, 90, 50, 45, 90)
    assert s.sample_count == s.total_samples == 5
    assert s.invalid_samples == 0 and s.unit == "%"
    assert s.standard_deviation == pytest.approx(math.sqrt(570))


def test_nearest_rank():
    assert A.summarize(range(1, 21)).p95 == 19


def test_even_median():
    assert A.summarize([4, 2, 8, 6]).median == 5


@pytest.mark.parametrize("values", [[], [None, float("nan")]])
def test_no_valid_samples(values):
    s = A.summarize(values)
    assert s.sample_count == 0 and s.invalid_samples == len(values)
    assert all(getattr(s, key) is None for key in ("minimum", "maximum", "mean", "median", "p95", "standard_deviation"))


@pytest.mark.parametrize("value", [None, True, False, "50", "bad", float("nan"), float("inf"), -float("inf"), {}, -1, 101])
def test_invalid_percent(value):
    s = A.summarize([0, 100, value], "%", 0, 100)
    assert (s.sample_count, s.invalid_samples, s.mean) == (2, 1, 50)


def test_single_and_repeated():
    for values in ([0], [7, 7, 7]):
        s = A.summarize(values)
        assert s.minimum == s.maximum == s.mean == s.median == s.p95 == values[0]
        assert s.standard_deviation == 0


def test_decimal():
    assert A.summarize([Decimal("12.5"), 15.5]).mean == 14


def test_generator():
    assert A.summarize(i for i in range(5)).mean == 2


def test_invalid_bounds():
    with pytest.raises(ValueError):
        A.summarize([], minimum=10, maximum=0)


def test_cpu_missing():
    s = A.cpu_statistics([{"usage_percent": 25}, {}])
    assert (s.mean, s.invalid_samples) == (25, 1)


def test_memory_swap_unavailable():
    s = A.memory_statistics(iter([
        {"ram_usage_percent": 70, "swap_total": 0, "swap_usage_percent": 0},
        {"ram_usage_percent": 80, "swap_total": 1024, "swap_usage_percent": 0},
        {"ram_usage_percent": 90, "swap_total": 2048, "swap_usage_percent": 20},
        {"ram_usage_percent": None, "swap_usage_percent": 50},
    ]))
    assert (s["ram"].mean, s["ram"].invalid_samples) == (80, 1)
    assert (s["swap"].mean, s["swap"].sample_count, s["swap"].invalid_samples) == (10, 2, 2)


def disk(snapshot, mountpoint, total, used, usage):
    return dict(snapshot_id=snapshot, mountpoint=mountpoint, total_bytes=total, used_bytes=used, usage_percent=usage)


def test_disk_weighted_per_snapshot():
    rows = [disk(2,"C",100,0,0), disk(1,"C",100,90,90), disk(1,"D",900,90,10)]
    s = A.disk_statistics(rows)
    assert s["aggregate"].sample_count == 2
    assert s["aggregate"].mean == pytest.approx(9)  # (18% + 0%)/2
    assert s["partitions"]["C"].mean == 45
    assert s["partitions"]["D"].sample_count == 1


@pytest.mark.parametrize("total,used", [(0,0), (100,101), (100,-1), (None,1), (100,None)])
def test_disk_invalid_capacity(total, used):
    s = A.disk_statistics([disk(1,"C",100,50,50), disk(1,"D",total,used,10)])
    assert s["aggregate"].sample_count == 0
    assert s["aggregate"].invalid_samples == 1


def test_disk_duplicate():
    row = disk(1,"C",100,50,50)
    s = A.disk_statistics([row, row])
    assert s["aggregate"].invalid_samples == 1
    assert s["partitions"]["C"].invalid_samples == 1


@pytest.mark.parametrize("row", [{}, disk(1,"",100,50,50), disk(0,"C",100,50,50)])
def test_disk_bad_identity(row):
    with pytest.raises(ValueError):
        A.disk_statistics([row])


def test_disk_empty():
    s = A.disk_statistics([])
    assert s["partitions"] == {} and s["aggregate"].mean is None


def test_network_units_and_missing():
    s = A.network_statistics([{"upload_speed": 0, "download_speed": 1024}, {"upload_speed": -1}])
    assert s["upload_speed"].mean == 0 and s["upload_speed"].invalid_samples == 1
    assert s["download_speed"].mean == 1024 and s["download_speed"].unit == "B/s"


def test_disk_io():
    s = A.disk_io_statistics([{"read_speed": 2048, "write_speed": None}])
    assert s["read_speed"].mean == 2048 and s["write_speed"].mean is None


def test_collection():
    s = A.collection_statistics([{"collection_time_ms": 15}, {"collection_time_ms": -2}])
    assert (s.mean, s.invalid_samples, s.unit) == (15, 1, "ms")


def test_resource_contract_and_no_mutation():
    cpu = [{"usage_percent": 80}]
    result = A.resource_statistics(cpu=cpu, memory=[], disk=[], network=[])
    assert set(result) == {"cpu", "memory", "disk", "network"}
    assert result["cpu"].mean == 80
    assert result["memory"]["ram"].mean is None
    assert cpu == [{"usage_percent": 80}]
