import pytest

from services.monitor_service import MonitorService


@pytest.fixture
def monitor():

    service = MonitorService()

    yield service

    service.stop()


def test_system_information(monitor):

    system = monitor.get_system_info()

    assert "hostname" in system
    assert "os" in system
    assert "architecture" in system
    assert system["uptime_seconds"] >= 0


def test_snapshot_structure(monitor):

    snapshot = monitor.get_snapshot()

    required_keys = [
        "timestamp",
        "system",
        "cpu",
        "memory",
        "disk",
        "network",
        "process",
        "process_metadata",
        "collection_time_ms"
    ]

    for key in required_keys:

        assert key in snapshot


def test_snapshot_cpu_usage(monitor):

    snapshot = monitor.get_snapshot()

    assert (
        0 <= snapshot["cpu"]["usage_percent"]
        <= 100
    )


def test_snapshot_memory_usage(monitor):

    snapshot = monitor.get_snapshot()

    ram = snapshot["memory"]["ram"]

    assert 0 <= ram["usage_percent"] <= 100


def test_collection_time(monitor):

    snapshot = monitor.get_snapshot()

    assert snapshot["collection_time_ms"] >= 0


def test_process_initial_state(monitor):

    snapshot = monitor.get_snapshot()

    assert snapshot["process_metadata"]["is_ready"] is False

    assert snapshot["process"]["processes"] == []


def test_worker_stop(monitor):

    monitor.start()
    monitor.stop()

    assert monitor.process_worker.is_running() is False


def test_snapshot_without_physical_partitions(monitor, monkeypatch):
    monkeypatch.setattr("core.disk_monitor.psutil.disk_partitions", lambda all=False: [])
    snapshot = monitor.get_snapshot()
    assert snapshot["disk"]["partitions"] == []
    assert "io" in snapshot["disk"]
    assert "usage_percent" in snapshot["cpu"]
    assert "ram" in snapshot["memory"]
    assert "io" in snapshot["network"]
