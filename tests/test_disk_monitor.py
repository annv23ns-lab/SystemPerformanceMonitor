from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.disk_monitor import DiskMonitor


def test_disk_partitions():
    monitor = DiskMonitor()

    partitions = monitor.get_partitions()

    assert isinstance(partitions, list)
    # Containers may legitimately expose no physical partitions.
    for partition in partitions:
        assert {"device", "mountpoint", "filesystem", "total", "used",
                "free", "usage_percent"} <= partition.keys()


def test_disk_usage_range():
    monitor = DiskMonitor()

    for partition in monitor.get_partitions():

        assert 0 <= partition["usage_percent"] <= 100


def test_disk_capacity():
    monitor = DiskMonitor()

    for partition in monitor.get_partitions():

        assert partition["total"] > 0

        assert (
            0 <= partition["used"]
            <= partition["total"]
        )

        assert (
            0 <= partition["free"]
            <= partition["total"]
        )


def test_disk_io():
    monitor = DiskMonitor()

    io = monitor.get_io_speed()

    assert "read_speed" in io
    assert "write_speed" in io

    if io["read_speed"] is not None:
        assert io["read_speed"] >= 0

    if io["write_speed"] is not None:
        assert io["write_speed"] >= 0


def test_disk_info_structure():
    monitor = DiskMonitor()

    info = monitor.get_disk_info()

    assert "partitions" in info
    assert "io" in info


@pytest.mark.parametrize("device,mountpoint,filesystem", [
    ("C:\\", "C:\\", "NTFS"),
    ("/dev/sda1", "/", "ext4"),
])
def test_partition_mapping_across_platforms(monkeypatch, device, mountpoint, filesystem):
    partition = SimpleNamespace(device=device, mountpoint=mountpoint, fstype=filesystem)
    enumerate_partitions = Mock(return_value=[partition])
    usage = Mock(return_value=SimpleNamespace(total=1000, used=400, free=600, percent=40.0))
    monkeypatch.setattr("core.disk_monitor.psutil.disk_partitions", enumerate_partitions)
    monkeypatch.setattr("core.disk_monitor.psutil.disk_usage", usage)

    assert DiskMonitor().get_partitions() == [{
        "device": device, "mountpoint": mountpoint, "filesystem": filesystem,
        "total": 1000, "used": 400, "free": 600, "usage_percent": 40.0,
    }]
    enumerate_partitions.assert_called_once_with(all=False)
    usage.assert_called_once_with(mountpoint)


def test_no_physical_partitions(monkeypatch):
    enumerate_partitions = Mock(return_value=[])
    usage = Mock()
    monkeypatch.setattr("core.disk_monitor.psutil.disk_partitions", enumerate_partitions)
    monkeypatch.setattr("core.disk_monitor.psutil.disk_usage", usage)

    assert DiskMonitor().get_partitions() == []
    enumerate_partitions.assert_called_once_with(all=False)
    usage.assert_not_called()


def test_inaccessible_partition_is_skipped(monkeypatch):
    partitions = [
        SimpleNamespace(device="/dev/sda1", mountpoint="/unavailable", fstype="ext4"),
        SimpleNamespace(device="/dev/sdb1", mountpoint="/data", fstype="ext4"),
    ]
    monkeypatch.setattr("core.disk_monitor.psutil.disk_partitions", Mock(return_value=partitions))
    usage = Mock(side_effect=[PermissionError("unavailable"),
                              SimpleNamespace(total=1000, used=400, free=600, percent=40.0)])
    monkeypatch.setattr("core.disk_monitor.psutil.disk_usage", usage)

    result = DiskMonitor().get_partitions()
    assert len(result) == 1
    assert result[0]["mountpoint"] == "/data"
    assert result[0]["usage_percent"] == 40.0
    assert usage.call_count == 2


def test_disk_io_unavailable(monkeypatch):
    monkeypatch.setattr("core.disk_monitor.psutil.disk_io_counters", Mock(return_value=None))
    assert DiskMonitor().get_io_speed() == {
        "read_speed": None, "write_speed": None, "read_count": None,
        "write_count": None, "total_read": None, "total_write": None,
    }
