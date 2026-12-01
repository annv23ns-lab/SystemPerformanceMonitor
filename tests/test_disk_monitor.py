from core.disk_monitor import DiskMonitor


def test_disk_partitions():
    monitor = DiskMonitor()

    partitions = monitor.get_partitions()

    assert isinstance(partitions, list)
    assert len(partitions) > 0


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
