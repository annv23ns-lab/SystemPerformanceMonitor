from unittest.mock import patch

from core.cpu_monitor import CPUMonitor


def test_cpu_core_count():
    monitor = CPUMonitor()

    assert monitor.physical_cores > 0
    assert monitor.logical_cores > 0

    assert (
        monitor.logical_cores
        >= monitor.physical_cores
    )


def test_cpu_usage():
    monitor = CPUMonitor()

    usage = monitor.get_usage()

    assert 0 <= usage <= 100


def test_per_core_usage():
    monitor = CPUMonitor()

    usage = monitor.get_per_core_usage()

    assert len(usage) == monitor.logical_cores

    for value in usage:
        assert 0 <= value <= 100


def test_cpu_info_structure():
    monitor = CPUMonitor()

    info = monitor.get_cpu_info()

    assert "physical_cores" in info
    assert "logical_cores" in info
    assert "usage_percent" in info
    assert "per_core_usage" in info
    assert "frequency" in info


def test_frequency_unavailable():
    monitor = CPUMonitor()

    with patch(
        "core.cpu_monitor.psutil.cpu_freq",
        return_value=None
    ):
        frequency = monitor.get_frequency()

        assert frequency["current"] is None
        assert frequency["min"] is None
        assert frequency["max"] is None
